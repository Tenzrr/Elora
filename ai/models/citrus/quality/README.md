# Citrus produce-quality baseline (orange and lemon)

Interim research baseline, not production or field-accepted. Labels are visual
dataset labels: they do not certify food safety, shelf life, firmness or grade.

## Data
- Source: Mendeley "Spoiled and fresh fruit inspection dataset" v1,
  DOI 10.17632/6ps7gtp2wg.1, CC BY 4.0 (per-image rights not verified).
- Archive: 99,928,214 bytes, SHA-256
  9ff1c7efeb7c130f6d476adbee5c007a12df4d69960eb2356f0b34fedb75c59c.
- Used only the orange and lemon folders (F_ = fresh, S_ = spoiled): 4,000
  images. The other 12,000 (other fruits) were never trained on. They were
  used only for a 180-image unsupported-fruit probe.
- Audit: 445 exact duplicates (all in F_Lemon, so fresh lemon fell from 1,000
  to 555) and 1 confirmed near-duplicate excluded. 3,554 images used.
- Split (seed 45, stratified by subtype and label, grouped by pHash cluster):
  2,539 train / 506 validation / 509 test. No source plant or session IDs;
  groups are derived, so burst shots can still straddle splits.

## Model
- Input: RGB, resize_with_pad to 224x224, float32 0-255 (see
  evidence/preprocessing.json). Normalisation is inside the model.
- MobileNetV2 (ImageNet, frozen), GAP, Dropout 0.2, 2-way softmax.
  Class order: ["fresh", "spoiled"]. Adam 0.001, batch 32, class weights,
  train-only augmentation, best checkpoint by validation loss.
- Compared on validation: MobileNetV2 frozen, EfficientNetB0 frozen,
  EfficientNetB0 fine-tuned. Rule fixed in advance: keep MobileNetV2 unless
  an EfficientNet run beats it by more than 0.01 macro F1. MobileNetV2 selected.

## Held-out test result (evaluated once)
- 501/509 correct (98.4%), macro F1 0.984.
- Orange 98.9% (284 images), lemon 97.8% (225). Fresh-lemon recall 83/87.
- Test images with no close train lookalike: 8 errors in 293 (macro F1 0.972).
  Treat the headline figure as optimistic.

## Limitations
- Source "lemon" images look like green lime-like fruit; lime is out of scope.
  Source labels kept, not relabelled.
- No calibration and no acceptance threshold; raw softmax is not confidence.
- No fruit rejection: other fruits still receive a label, many at raw score >= 0.9.
- No Sri Lankan market or field evaluation. Backgrounds checked only on samples.
- Trained on square 224x224 upright photos; the app must send square images.

