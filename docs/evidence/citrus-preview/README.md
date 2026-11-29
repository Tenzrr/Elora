# Optional citrus quality CNN preview

Recorded 29 November 2026. Dev 2. This is an extra research demonstration on
top of the interim scan upload/status contract. It connects a selected citrus
fruit photo to the saved MobileNetV2 quality checkpoint and shows its predicted
class in the app. It is not a confirmed quality assessment, a food-safety
decision, or a completed REQ-1.3/REQ-1.4 result.

## Boundary and files

`POST /api/v1/scans/preview/quality` is a verified-Firebase-user,
development-only multipart request. The API validates the upload with the
existing safe decoder, then decodes its original bytes with EXIF orientation
applied. It checks the checkpoint SHA-256, applies the notebook's RGB 224x224
padded preprocessing, and returns a class ID, the selected subtype, model
ID/version and an experimental notice. It discards the photo after inference.
It does not save a scan or result and does not change the existing
`POST /api/v1/scans` job, which still ends `failed / MODEL_UNAVAILABLE`.

| File | Purpose |
| --- | --- |
| `backend/app/core/config.py` | Adds `CITRUS_PREVIEW_MODEL_PATH`; no path or weight is committed. |
| `backend/app/modules/produce_quality/preview.py` | Verifies the recorded checkpoint hash, loads Keras once and runs the notebook's input pipeline. |
| `backend/app/modules/produce_quality/schemas.py` | Types the two labels, echoed subtype and fixed model identity without inventing confidence. |
| `backend/app/modules/crop_health/router.py` | Reuses bounded upload validation and verified identity; exposes the separate preview route only outside production. |
| `backend/tests/test_citrus_preview.py` | Covers auth/env gates, selection limits, checksum rejection, inference failure and response shape with an injected predictor. |
| `docs/api-contracts.md` | Explains why preview is separate from the persisted scan and assessment schemas. |
| `mobile/lib/features/produce_quality/quality_provider.dart` | Sends the selected photo to preview and drops stale responses after an account/photo change. |
| `mobile/lib/features/produce_quality/quality_screen.dart` | Adds a distinct experimental prediction card and warning; the labelled fixture cards below it remain fixtures. |
| `mobile/lib/l10n/app_en.arb`, `app_si.arb`, `app_ta.arb` | Localize the preview action, progress, notice and errors. Sinhala/Tamil wording review remains open. |
| `mobile/test/quality_preview_test.dart` | Checks the preview request, result card and unavailable state with a mock API. |
| `ai/models/citrus/quality/evidence/` | Label map, preprocessing record and reference predictions copied from the training artifacts. |

## Recorded model facts

- Checkpoint: `citrus_quality_best.keras` SHA-256
  `328413f25bd9472270454e86eac7358e7f219afb7b5409aa4b630f252ad80bd2`.
  TensorFlow CPU 2.21 loads the `(224, 224, 3) -> 2` model with
  `compile=False`.
- Class order: `["fresh", "spoiled"]`, two-way softmax. Scores are raw and
  uncalibrated.
- Preprocessing: RGB, EXIF orientation applied, `tf.image.resize_with_pad` to
  224x224, float32 0-255. Normalization is inside the model.
- Supported subtypes: `orange` and `lemon`. The model does not verify that the
  selected subtype matches the photographed fruit.
- Source dataset: FRUIT-16K, DOI `10.17632/6ps7gtp2wg.1`, declared CC BY 4.0 on
  the dataset page; per-image rights were not independently verified.
- Recorded test split: 509 images, 8 errors, accuracy `0.9843`, macro F1
  `0.9841`. Recorded validation macro F1 for the selected frozen MobileNetV2
  was `0.9980`. These are internal split metrics, not a Sri Lankan field
  evaluation or a calibrated field-performance claim.

On mobile, `selectCropImage` keeps `imageQuality: 90` and does not square-crop.
The backend applies `resize_with_pad` to non-square photos. The preview sends
the raw uploaded bytes to the predictor without a second server-side JPEG
encode.

The metadata in `ai/models/citrus/quality/evidence/` records the class order,
preprocessing and five reference predictions. The checkpoint and dataset images
are intentionally not in Git.

## Recorded checks

- Backend syntax: `python3 -m py_compile` passed for the new/changed backend
  files.
- Mobile: `flutter analyze` reported no issues; `flutter test
  test/quality_screen_test.dart test/quality_preview_test.dart` passed all six
  tests. These use synthetic images and a mock API, not live inference.
- `flutter gen-l10n` regenerated the localization bindings for the new keys.
- The optional direct-predictor test in `backend/tests/test_citrus_preview.py`
  is skipped unless `CITRUS_PREVIEW_MODEL_PATH` and `CITRUS_FIXTURE_DIR` are
  set. It checks the predicted class and compares the two scores with
  `reference_predictions.json` within `1e-2`. It was not run in this change.
- Backend pytest was not run in this environment because the existing local
  FastAPI/Starlette versions also fail the older tomato preview tests. The
  configured backend environment owner runs pytest separately.

No Android device or emulator screenshot is recorded here. A live check still
requires the configured Firebase session, database, API and local checkpoint.

## Run the demo

From a worktree with the ignored Firebase/database setup and
`mobile/config/dev.json` provisioned:

```powershell
$env:CITRUS_PREVIEW_MODEL_PATH='C:\path\to\citrus_quality_best.keras'
.\.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --port 8001
```

Set the ignored `mobile/config/dev.json` `API_BASE_URL` to
`http://10.0.2.2:8001`; run
`flutter run --dart-define-from-file=config/dev.json` from `mobile/` on the
Android emulator. Open Quality, choose Orange or Lemon, add a fruit photo, then
tap **Preview with trained model**. The saved-upload button remains a separate
demonstration of the persisted `MODEL_UNAVAILABLE` job, and the fixture cards
below the live preview are visibly labelled fixtures.

## Limits

The baseline has uncalibrated softmax outputs, no validated out-of-domain
rejection, no independent Sri Lankan field set, no agronomy label review, and no
reviewed care or food-safety advice. The preview deliberately does not publish a
numeric confidence, percentage, treatment, saved diagnosis or shared
`model_contract.json` result. It is disabled in `APP_ENV=production`. The full
online scan flow still needs private image handling, model serving,
calibration/abstention, durable result persistence and the REQ-1.4 presentation
checks.
