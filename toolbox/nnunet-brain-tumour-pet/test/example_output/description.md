# Expected output

`segmentations/2.25.317810335062603525300440155123319912937.dcm` is the
reference DICOM SEG for the committed synthetic `SYNTH-FET-002` input series.
It holds one segment, `Label 1` (tumour), and is unmodified tool output.

The reference source SeriesInstanceUID is
`2.25.317810335062603525300440155123319912937`.

Because the input is a phantom, its true lesions are known. The reference
mask (25.6 mL in two regions) covers 99% of the main lesion and 87% of the
small lesion, does not mark the venous sinuses, and has no region away from
the lesions. Its Dice score against the phantom's lesion geometry is 0.83: the
model includes the blurred rim around each lesion and part of the necrotic
core.

The tool does not copy Synthetic Data (0008,001C) or the input's
`ImageComments` into the SEG. The SEG is derived from the synthetic input and
falls under the same licence; see
[`../example_input/DATA_LICENSE.md`](../example_input/DATA_LICENSE.md).

## Integration review

This is a committed reference fixture. The onboarding runner never overwrites
it; generated files are written to `test/actual_output/`.

Compare the generated result semantically with this reference:

- it is a valid DICOM Segmentation object that references the supplied series;
- it contains the expected segmentation label and a non-empty region;
- it is spatially aligned with the source series.

Do not compare generated DICOM identifiers or timestamps byte-for-byte.
Voxel masks are reproducible run to run on the same machine, but small
differences may appear across GPU hardware and driver versions. Compare with
a Dice threshold of 0.99 rather than expecting exact equality.
