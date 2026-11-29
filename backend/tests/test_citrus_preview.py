import hashlib
import importlib
import io
import json
import os
from pathlib import Path
from uuid import uuid4

import pytest
from PIL import Image

from conftest import signed_in

PREVIEW_PATH = "/api/v1/scans/preview/quality"


def picture(fmt="JPEG", size=(32, 24)):
    output = io.BytesIO()
    Image.new("RGB", size, "orange").save(output, fmt)
    return output.getvalue()


def preview(client, headers, fields, image=None):
    return client.post(
        PREVIEW_PATH,
        headers=headers,
        data=fields,
        files={
            "image": (
                "citrus.jpg",
                picture() if image is None else image,
                "image/jpeg",
            )
        },
    )


def test_citrus_preview_requires_verified_user_and_model_configuration(api, monkeypatch):
    client, _, app = api
    alice = signed_in(client)
    fields = {"crop_slug": "citrus", "task": "quality", "subtype": "orange"}
    files = {"image": ("citrus.jpg", picture(), "image/jpeg")}

    assert client.post(PREVIEW_PATH, data=fields, files=files).status_code == 401
    assert (
        client.post(
            PREVIEW_PATH,
            headers=signed_in(client, "unverified"),
            data=fields,
            files=files,
        ).status_code
        == 403
    )
    assert client.post(PREVIEW_PATH, headers=alice, data=fields, files=files).status_code == 503

    app.state.settings.citrus_preview_model_path = "test-citrus.keras"
    module = importlib.import_module("app.modules.crop_health.router")
    seen = []
    monkeypatch.setattr(
        module,
        "predict_quality",
        lambda model_path, image: seen.append((model_path, image)) or "fresh",
    )

    response = client.post(PREVIEW_PATH, headers=alice, data=fields, files=files)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["label_id"] == "fresh"
    assert body["subtype"] == "orange"
    assert body["model_id"] == "citrus-quality-mobilenetv2"
    assert body["model_version"] == "baseline-2026-11-29"
    assert "not a confirmed assessment" in body["notice"]
    assert "confidence" not in body
    assert "top_predictions" not in body
    assert seen[0][0] == "test-citrus.keras"
    assert seen[0][1] == files["image"][1]

    app.state.settings.app_env = "production"
    assert client.post(PREVIEW_PATH, headers=alice, data=fields, files=files).status_code == 403


@pytest.mark.parametrize(
    "fields",
    [
        {"crop_slug": "citrus", "task": "quality"},
        {"crop_slug": "citrus", "task": "quality", "subtype": "lime"},
        {"crop_slug": "citrus", "task": "quality", "subtype": "mandarin"},
        {"crop_slug": "citrus", "task": "quality", "subtype": "ORANGE"},
        {"crop_slug": "tomato", "task": "disease"},
        {"crop_slug": "tomato", "task": "quality", "subtype": "orange"},
        {"crop_slug": "citrus", "task": "disease", "subtype": "orange"},
    ],
)
def test_citrus_preview_selection_validation(api, monkeypatch, fields):
    client, _, app = api
    alice = signed_in(client)
    app.state.settings.citrus_preview_model_path = "test-citrus.keras"
    module = importlib.import_module("app.modules.crop_health.router")
    called = []
    monkeypatch.setattr(module, "predict_quality", lambda *args: called.append(args) or "fresh")

    response = preview(client, alice, fields)
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "UNSUPPORTED_SCAN"
    assert called == []


def test_citrus_preview_rejects_plant_selection(api):
    client, _, app = api
    alice = signed_in(client)
    app.state.settings.citrus_preview_model_path = "test-citrus.keras"

    response = preview(
        client,
        alice,
        {
            "crop_slug": "citrus",
            "task": "quality",
            "subtype": "orange",
            "plant_id": str(uuid4()),
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "UNSUPPORTED_SCAN"


def test_citrus_preview_inference_failure_is_unavailable(api, monkeypatch):
    client, _, app = api
    alice = signed_in(client)
    app.state.settings.citrus_preview_model_path = "test-citrus.keras"
    module = importlib.import_module("app.modules.crop_health.router")
    monkeypatch.setattr(
        module,
        "predict_quality",
        lambda *args: (_ for _ in ()).throw(ValueError("bad checkpoint")),
    )

    response = preview(client, alice, {"crop_slug": "citrus", "task": "quality", "subtype": "lemon"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "MODEL_UNAVAILABLE"


def test_citrus_preview_checksum_is_rejected_before_tensorflow_load(tmp_path):
    from app.modules.produce_quality.preview import _model

    _model.cache_clear()
    wrong = tmp_path / "wrong.keras"
    wrong.write_bytes(b"not the recorded checkpoint")
    with pytest.raises(ValueError, match="checksum"):
        _model(str(wrong))
    _model.cache_clear()


@pytest.mark.skipif(
    not (os.getenv("CITRUS_PREVIEW_MODEL_PATH") and os.getenv("CITRUS_FIXTURE_DIR")),
    reason="Set CITRUS_PREVIEW_MODEL_PATH and CITRUS_FIXTURE_DIR to run the direct predictor check.",
)
def test_direct_predictor_matches_reference_predictions():
    pytest.importorskip("tensorflow")
    from app.modules.produce_quality.preview import LABELS, predict_scores

    model_path = os.environ["CITRUS_PREVIEW_MODEL_PATH"]
    fixture_dir = Path(os.environ["CITRUS_FIXTURE_DIR"])
    reference_file = fixture_dir / "reference_predictions.json"
    if not reference_file.exists():
        reference_file = Path(model_path).parent / "reference_predictions.json"
    if not reference_file.exists():
        reference_file = (
            Path(__file__).resolve().parents[2]
            / "ai/models/citrus/quality/evidence/reference_predictions.json"
        )
    references = json.loads(reference_file.read_text(encoding="utf-8"))

    for reference in references:
        image_path = fixture_dir / reference["original_path"]
        if not image_path.exists():
            pytest.skip(f"Missing reference image: {image_path}")
        if reference.get("sha256"):
            assert hashlib.sha256(image_path.read_bytes()).hexdigest() == reference["sha256"]
        scores = predict_scores(model_path, image_path.read_bytes())
        predicted = LABELS[int(max(range(len(scores)), key=scores.__getitem__))]
        assert predicted == reference["predicted_label"]
        assert scores == pytest.approx(reference["scores_in_class_order"], abs=1e-2)
