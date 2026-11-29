from typing import Literal

from pydantic import BaseModel


class QualityPreviewResult(BaseModel):
    label_id: Literal["fresh", "spoiled"]
    subtype: Literal["orange", "lemon"]
    model_id: Literal["citrus-quality-mobilenetv2"] = "citrus-quality-mobilenetv2"
    model_version: Literal["baseline-2026-11-29"] = "baseline-2026-11-29"
    notice: str = (
        "Experimental prediction from a photo; not a confirmed assessment. "
        "The model does not verify the selected orange or lemon subtype. "
        "Raw scores are uncalibrated and no care, food-safety or storage advice is provided."
    )
