# EasyPath Annotator · General edition

Mark tissue, record a waveform event, review a table, or label a frame in a recording. Annotator stores the work alongside your data rather than rewriting the source. It runs locally without an EasyPath Server account.

**Start here:** choose [a native download](#downloads), then [Open data](#open-data). For traditional point, polygon, tag and word annotations, jump to [slide controls](#use-the-annotator).

## Downloads

Download the [latest General release](https://github.com/whs2009/EasyPath-Annotator/releases/latest) and verify it against [SHA256SUMS](https://github.com/whs2009/EasyPath-Annotator/releases/latest/download/SHA256SUMS). The media features below require v0.3.0-general.1 or newer.

| Platform | Release asset |
|---|---|
| Windows x86-64 | [EasyPath-Slide-Annotator-windows-x64.exe](https://github.com/whs2009/EasyPath-Annotator/releases/latest/download/EasyPath-Slide-Annotator-windows-x64.exe) |
| macOS Apple silicon | [EasyPath-Slide-Annotator-macos-arm64.dmg](https://github.com/whs2009/EasyPath-Annotator/releases/latest/download/EasyPath-Slide-Annotator-macos-arm64.dmg) |
| macOS Intel | [EasyPath-Slide-Annotator-macos-x64.dmg](https://github.com/whs2009/EasyPath-Annotator/releases/latest/download/EasyPath-Slide-Annotator-macos-x64.dmg) |
| Ubuntu x86-64 | [EasyPath-Slide-Annotator-ubuntu-x64.AppImage](https://github.com/whs2009/EasyPath-Annotator/releases/latest/download/EasyPath-Slide-Annotator-ubuntu-x64.AppImage) |
| Ubuntu ARM64 | [EasyPath-Slide-Annotator-ubuntu-arm64.AppImage](https://github.com/whs2009/EasyPath-Annotator/releases/latest/download/EasyPath-Slide-Annotator-ubuntu-arm64.AppImage) |
| CentOS Stream 9 x86-64 | [EasyPath-Slide-Annotator-centos-stream9-x64.AppImage](https://github.com/whs2009/EasyPath-Annotator/releases/latest/download/EasyPath-Slide-Annotator-centos-stream9-x64.AppImage) ([SHA-256](https://github.com/whs2009/EasyPath-Annotator/releases/latest/download/EasyPath-Slide-Annotator-centos-stream9-x64.AppImage.sha256)) |

The separate CentOS checksum covers only its AppImage. The SHA256SUMS file covers all six targets.

On Windows, compare `Get-FileHash .\<filename> -Algorithm SHA256` with the published checksum. On macOS use `shasum -a 256`, then open the DMG. On Ubuntu or CentOS use `sha256sum` and give the AppImage execute permission before launching it. No Python installation is needed for packaged downloads. Follow your organization's signing and execution policies.

## Open data

Select **Open data** in the upper left. The choice determines how a file is interpreted. A CSV of independent cases is a **1D table**; a CSV of sensor measurements ordered by time is a **1D time series**. Similarly, a DICOM microscopy slide and a CT series use different readers.

| Menu choice | Input | First steps |
|---|---|---|
| Whole-slide image | Supported scanner images, EP, DICOM WSI | Choose one or more files, then use Slide and Frame. |
| DICOM series | Monochrome CT or MR slices, or a spatial multi-frame instance | Select one member. Keep the series together in its own folder. |
| 1D time series | CSV/TSV with a header and increasing seconds in column one, or continuous EDF/BDF | Change **Span (s)**, **Start (s)** and **First channel**. |
| 1D table | CSV, TSV or XLSX | Choose the worksheet number for Excel, find a value and double-click a cell. |
| Video or GIF | GIF, MP4, MOV, AVI, WebM or MKV with a supported codec | Play, pause, scrub or step to a frame. Audio is not played. |

### Explore a volume

1. For a multi-file study, choose one DICOM instance in the series you want. Matching study and series identifiers determine membership. Position, not filename, determines slice order. Leave the source folder unchanged while working.
2. Set **Center** and **Width** for the display window. Use the frame bar to move through the stack. For two or more slices, check **3D reconstruction**.
3. Click a slice to move the linked crosshairs. For cardinal acquisitions the panes are axial, coronal and sagittal. For oblique stacks the labels describe the acquisition grid instead of claiming anatomical planes.
4. Drag the lower-right volume or change **Yaw** and **Pitch**. This is a downsampled maximum-intensity projection (MIP); bright structures can obscure others. Check the source slices for detail. Uncheck reconstruction to return to the frame view.

The reader needs spatial orientation, positions and pixel spacing. Duplicate positions, tilted stacks and nonuniform spacing are not interpolated. Separate phases, localizers and reconstructions before retrying. Display is for research and education, not clinical diagnosis.

### Try a waveform

Save this example as `sample.csv` and open it as a time series, then as a table. The first view respects the different intervals between samples; the second shows the original rows.

```csv
seconds,lead_I,lead_II
0,0.10,0.06
0.08,0.21,0.12
0.17,-0.13,-0.04
0.31,0.03,0.08
```

Times are seconds from the first sample. Each trace has its own displayed range. At wide spans the reader preserves the minimum and maximum within each display column. Continuous EDF and BDF channels retain their individual sampling rates. Discontinuous recordings and embedded EDF+ event tracks are not interpreted. Page Up and Page Down step through a window or frame.

### Portable media sidecars

For the new formats, keep the original filename and its `.easypath-*.json` file together. For example, `sample.csv.easypath-table.json` overlays the changed cells and `sample.csv.easypath-signal.json` contains intervals. These are separate interpretations of the same CSV. Additional worksheets have separate files. A DICOM sidecar is stored next to the spatially first source instance; transfer the **whole series** and its companion together.

The desktop tools check source identity before applying edits. A different recording or a changed series must not be substituted. These media companions are not the point, polygon, tag and word files used for EasyPath Server slide import. They do not flatten or overwrite the original pixels, samples or workbook.

### Annotate without rewriting the data

- **Movie or DICOM:** pause or step to the desired frame. Type a label and click the image for a point, or choose **Set frame note** for the whole frame. Exit 3D reconstruction before marking a DICOM slice. In reconstruction mode clicks move the linked cursor.
- **Signal:** enter a label and drag across a time interval. The interval applies across the recording, not just the trace under the pointer.
- **Table:** double-click a cell, edit its displayed text and choose **Apply**. Use **Find next** to cycle through matching cells, including edits. Excel formulas are not recalculated.
- **Review:** use **Annotations** to inspect and remove individual marks. Use Undo/Redo or Ctrl+Z/Ctrl+Y and **Save** or Ctrl+S. Closing with changes offers Save, Discard or Cancel. If the sidecar changed elsewhere, reopen it instead of overwriting a colleague's work.

## Supported slide formats

| Input | General reader | What to check |
|---|---|---|
| EasyPath `.ep` | EP v1/v2 tiles; v3 focal stack | Z changes frame; pyramid levels change zoom. |
| Aperio `.svs`, Leica `.scn`, Ventana `.bif`, Sakura `.svslide` | OpenSlide | Must be a supported scanner encoding, not just a matching extension. |
| Hamamatsu `.ndpi` | OpenSlide; recognized focal stacks have a separate bounded reader | NDP.read is **not** included. Not all scanner variants are supported. |
| MIRAX `.mrxs` | OpenSlide | Keep the index file and its companion directory together. |
| Tiled `.tif` / `.tiff` | EasyPath transformed pyramids, supported focal TIFFs and recognized scanner WSI | Generic flat photographs and arbitrary TIFFs are not supported WSI. |
| DICOM WSI `.dcm` / `.dicom` | VL Whole Slide Microscopy Image Storage | Select an instance and keep its companion series available. CT and MR are not WSI. |
| Philips JPEG XL **DICOM WSI** | Standards-based DICOM + JPEG XL decoder, **not** PixelEngine | Supported unsigned three-channel display cases; JPEG XL transfer syntax UIDs ending in .110, .111 and .112. High-bit samples are mapped to RGB8 for display. Not every instrument, profile or series is qualified. |
| Philips native `.isyntax` | **Not included** | Distinct from Philips DICOM WSI. Requires a separately authorized reader. |

## Use the annotator

1. Open the slide from a writable folder. The app looks beside it for sidecars with the **entire filename, including extension**, as their prefix. For a stack, select the intended frame before editing.
2. **Ctrl+P** opens point free draw. Set the class, layer and radius. Choose **Change to circle** for a hollow point. Q pans, W adds, E removes; right-click a visible point to delete.
3. **Ctrl+G** opens polygon free draw. Hover over tissue, press **Shift+Z** and trace. **Shift+A** steps back, **Shift+R** clears the draft, **Shift+S** finishes and merges overlapping same-class/layer polygons, and **Shift+D** clips. Right-click a visible polygon to remove it. **Ctrl+Z/Y** undoes/redoes session edits.
4. Use **Ctrl+Alt+T** for tags and **Ctrl+O** for words. The layer panel controls visibility and colors. Switch slides with Page Up/Down and focal planes with Shift+Page Up/Down. The minimap, rotation, scale, macro preview, metadata, fullscreen and PNG/JPEG view export are available while annotating.
5. Completed edits are saved beside the slide. **Ctrl+S** confirms all completed annotations on the current slide across frames; it does not finish a polygon draft. For `sample.ndpi`, look for `sample.ndpi.points.json`, `sample.ndpi.polygons.geojson`, `sample.ndpi.tags.json` and `sample.ndpi.words.json`. Only edited types need files. Do not upload the editor lock or a screenshot in place of annotations.
6. In EasyPath Server, open the **same slide**, then **Annotation → Import annotations → EasyPath** (not Legacy EasyPath). Select the matching native companions, inspect counts, confirm, and verify alignment and frame assignment. Imported annotations are then available for permitted training, mapping/manipulation or review; import does not itself train a model or register a slide.

See the [full controls and shortcuts](tools/slide_viewer/ANNOTATOR-GUIDE.md).

## The four standalone tools

| Task | Application | Result |
|---|---|---|
| Inspect a slide, stack, signal, table or movie | [Viewer](https://github.com/whs2009/EasyPath-Viewer) | Local display and review |
| Mark regions or record observations | [Annotator](https://github.com/whs2009/EasyPath-Annotator) | Companion files beside the source |
| Change a slide's storage format | [Converter](https://github.com/whs2009/EasyPath-Converter) | A new EP, pyramidal TIFF or DICOM WSI output |
| Align serial sections or arrange fragments | [Manipulator](https://github.com/whs2009/EasyPath-Manipulator) | A registered multi-frame slide or montage |

Download the **application** for your operating system, not GitHub's source ZIP. Each packaged tool runs locally without an EasyPath account. Keep originals and companion files together. Use a writable destination for outputs, and treat images, metadata, annotations and exported views as sensitive data.

## Scope and licensing

This General distribution contains **no Philips PixelEngine or Hamamatsu NDP.read SDK**. OpenSlide support for an NDPI is not a vendor license. For a restricted edition, first obtain vendor authorization covering the intended use and platform, then contact the EasyPath core team. Use public issues only for nonconfidential inquiries. Do not post slide images, barcodes, patient identifiers, license letters, credentials or annotation text.

The EasyPath-authored standalone source and examples in this repository are licensed under [Apache-2.0](LICENSE). Third-party components retain their own licenses and notices. The private EasyPath Server is not distributed or licensed by this repository. This software is not clinically validated.

Video decoding uses PyAV with FFmpeg libraries. Spreadsheet support uses openpyxl. See the bundled third-party notices for licensing information.

## Build from source

Use a clean Python 3.12 environment on a supported native machine, a C++17 compiler and CMake. Install `tools/slide_viewer/requirements-build.txt`, then run `python packaging/build.py` from a fresh checkout (Linux: under Xvfb for GUI tests). The [release workflow](.github/workflows/general.yml) lists Linux build dependencies. The build downloads hash-checked FLTK, compiles the native UI, freezes the local reader/codec engine with its license notices and tests the packaged app with generated nonclinical data. No credentials or private server checkout are required to build.
