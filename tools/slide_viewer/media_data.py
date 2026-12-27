"""Offline data readers. No patient database, browser, codec downloads or HTTP."""
import csv
import hashlib
import json
import os
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


class Notes:
    """Only deltas travel with the source; never rewrite an original."""
    def __init__(self, path, kind, key, editable):
        self.path = path.with_name(path.name + ".easypath-" + kind + ".json")
        self.identity = dict(format="EasyPath.Media/1", kind=kind, source=key)
        self.editable = editable
        self.saved = self.current = {}
        self.undo, self.redo = [], []
        self.version = self.revision()
        if self.version:
            doc = json.loads(self.path.read_bytes())
            require(all(doc.get(k) == v for k, v in self.identity.items()),
                    "This sidecar belongs to another version of the source.")
            values = doc["edits"]
            require(isinstance(values, dict) and all(isinstance(v, str) for v in values.values()),
                    "Invalid media annotations.")
            self.saved = self.current = values

    def revision(self):
        require(not self.path.is_symlink(), "Linked annotation files are not supported.")
        if self.path.exists():
            require(self.path.stat().st_size <= 64 * 1024**2, "Oversized sidecar.")
            return digest(self.path)

    def change(self, key, value):
        require(self.editable, "Viewer is read-only.")
        if value == self.current.get(key):
            return
        self.undo.append((key, self.current.get(key)))
        self.redo.clear()
        self.assign(key, value)

    def assign(self, key, value):
        if self.current is self.saved:
            self.current = self.current.copy()
        if value is None:
            self.current.pop(key, None)
        else:
            self.current[key] = value

    def step(self, back):
        source, dest = (self.undo, self.redo) if back else (self.redo, self.undo)
        if source and self.editable:
            key, value = source.pop()
            dest.append((key, self.current.get(key)))
            self.assign(key, value)

    def save(self):
        require(self.editable, "Viewer is read-only.")
        if self.current == self.saved:
            return
        raw = json.dumps(dict(self.identity, edits=self.current), ensure_ascii=False).encode()
        require(len(raw) <= 64 * 1024**2, "Oversized sidecar.")
        with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as tmp:
            name = Path(tmp.name)
        try:
            with name.open("wb") as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
            require(self.version == self.revision(), "Sidecar changed. Reopen the data before editing.")
            os.replace(name, self.path)
            self.saved = self.current
            self.version = hashlib.sha256(raw).hexdigest()
        finally:
            name.unlink(missing_ok=True)


def rows(path, sheet=0):
    if path.suffix.lower() == ".xlsx":
        from openpyxl import load_workbook
        book = load_workbook(path, read_only=True, keep_links=False)
        try:
            for row in book.worksheets[sheet].values:
                yield ["" if v is None else str(v) for v in row]
        finally:
            book.close()
        return
    for encoding in ("utf-8-sig", "cp950"):
        try:
            with path.open(encoding=encoding) as f:
                while f.read(1024 * 1024):
                    pass
            break
        except UnicodeDecodeError:
            if encoding == "cp950":
                raise
    with path.open(encoding=encoding, newline="") as f:
        sample = f.read(8192)
        f.seek(0)
        try:
            sep = csv.Sniffer().sniff(sample, delimiters=",\t;").delimiter
        except csv.Error:
            sep = "\t" if path.suffix.lower() == ".tsv" else ","
        for row in csv.reader(f, delimiter=sep):
            if row:
                yield row


class Table:
    def __init__(self, path, sheet=0):
        self.data = list(rows(path, sheet))
        require(len(self.data) > 1, "Expected a header and at least one data row.")
        self.fields = self.data.pop(0)
        require(self.fields and all(len(r) == len(self.fields) for r in self.data),
                "Data and header widths differ.")
        self.dims = len(self.data), len(self.fields)

    def cell(self, notes, r, c):
        if r < 0:
            return self.fields[c]
        return notes.current.get(f"{r}:{c}", self.data[r][c])


def edf(path):
    # EDF channels can have independent sampling rates. Keep each on its own clock.
    with path.open("rb") as f:
        h = f.read(256)
        n = int(h[252:256])
        size = int(h[184:192])
        records = int(h[236:244])
        duration = float(h[244:252])
        width = 3 if h.startswith(b"\xffBIOSEMI") else 2
        require(h[:8].strip() in (b"0", b"\xffBIOSEMI") and 0 < n <= 4096 and size == (n+1)*256
                and np.isfinite(duration) and duration > 0, "Invalid EDF/BDF header.")
        require(b"+D" not in h[192:198], "Discontinuous EDF/BDF needs a gap-aware reader.")
        def fields(length):
            return [f.read(length).decode("latin1").strip() for _ in range(n)]
        names = fields(16)
        fields(80)
        units = fields(8)
        lo, hi, a, b = [np.asarray(fields(8), dtype=float) for _ in range(4)]
        fields(80)
        counts = list(map(int, fields(8)))
    stride = sum(counts)
    available, extra = divmod(path.stat().st_size-size, max(1, stride*width))
    require(min(counts) > 0 and not extra and available > 0 and records in (-1, available), "Truncated EDF/BDF.")
    raw = np.memmap(path, mode="r", dtype="u1", offset=size, shape=(available, stride, width))
    channels, start = [], 0
    for i, name in enumerate(names):
        data = raw[:, start:start+counts[i]]
        start += counts[i]
        if name.endswith(" Annotations"):
            continue
        require(a[i] != b[i], "Invalid digital range.")
        x = data[:, :, -1].view("i1").astype("i4")
        for byte in range(width-2, -1, -1):
            x = (x << 8) + data[:, :, byte]
        y = (x.ravel()-a[i])*((hi[i]-lo[i])/(b[i]-a[i]))+lo[i]
        channels.append(((name+" "+units[i]).strip(), y, counts[i]/duration))
    return channels, available*duration


class Signals:
    def __init__(self, path):
        self.times = None
        if path.suffix.lower() in (".edf", ".bdf"):
            self.channels, self.duration = edf(path)
        else:
            it = rows(path)
            header = next(it)
            data = np.asarray([[float(x) if x.strip() else np.nan for x in r] for r in it], dtype=float)
            require(len(data) >= 2 and data.shape[1] == len(header) >= 2, "Expected seconds, then channels.")
            t = data[:, 0]
            require(np.isfinite(t).all() and (np.diff(t)>0).all(), "Time in seconds must increase.")
            self.times = t - t[0]
            self.duration = self.times[-1]
            self.channels = [(label, data[:, i], None) for i, label in enumerate(header[1:], 1)]
        require(self.channels and self.duration > 0, "No waveform channels.")
        self.dims = self.duration, len(self.channels)

    def envelope(self, channel, start, span, width):
        _, values, rate = self.channels[channel]
        if rate:
            first, end = int(start*rate), min(len(values), int((start+span)*rate)+1)
            t = np.arange(first, end)/rate
        else:
            first, end = self.times.searchsorted(start), self.times.searchsorted(start+span, side="right")
            t = self.times[first:end]
        y = values[first:end]
        good = np.isfinite(y)
        idx = np.clip(((t[good]-start)/span*width).astype(int), 0, width-1)
        out = np.full((width, 2), [np.inf, -np.inf])
        np.minimum.at(out[:, 0], idx, y[good])
        np.maximum.at(out[:, 1], idx, y[good])
        return out


class Movie:
    def __init__(self, path):
        self.gif = path.suffix.lower() == ".gif"
        if self.gif:
            self.reader = Image.open(path)
            self.dims = self.reader.n_frames, 0
        else:
            import av
            # A file-like handle and a demuxer allowlist exclude playlists and URLs.
            self.file = path.open("rb")
            try:
                self.reader = av.open(self.file, options={"protocol_whitelist":"file",
                    "format_whitelist":"mov,mp4,m4a,3gp,3g2,mj2,avi,matroska,webm,mpeg,mpegts,asf,flv"})
                self.stream = self.reader.streams.video[0]
                self.fps = float(self.stream.average_rate or 25)
                count = self.stream.frames
                if not count:
                    count = sum(1 for _ in self.reader.decode(self.stream))
                    self.reader.seek(0, stream=self.stream)
                require(count > 0, "Empty video.")
                self.dims = count, self.fps
                self.index = -1
                self.frames = self.reader.decode(self.stream)
            except Exception:
                self.close()
                raise

    def image(self, index):
        require(0 <= index < self.dims[0], "Frame outside recording.")
        if self.gif:
            self.reader.seek(index)
            return self.reader.convert("RGB"), max(20, self.reader.info.get("duration", 100))
        if index < self.index:
            self.reader.seek(0, stream=self.stream)
            self.frames = self.reader.decode(self.stream)
            self.index = -1
        while self.index < index:
            frame = next(self.frames)
            self.index += 1
            self.last = frame
        frame = self.last
        ms = 1000*(float(frame.duration*frame.time_base) if frame.duration else 1/self.fps)
        return frame.to_image().convert("RGB"), max(1, ms)

    def close(self):
        if hasattr(self, "reader"):
            self.reader.close()
        if hasattr(self, "file"):
            self.file.close()


def geometry(ds, group, sequence, name, fallback=None):
    for item in (group, getattr(ds, "SharedFunctionalGroupsSequence", [None])[0]):
        values = getattr(item, sequence, [])
        if values:
            return getattr(values[0], name, fallback)
    return getattr(ds, name, fallback)


class Volume:
    """Anchor a series by one member, sort spatially and reorient cardinal images to LPS."""
    def __init__(self, path):
        import pydicom as dicom
        from pydicom.errors import InvalidDicomError
        seed = dicom.dcmread(path, stop_before_pixels=True)
        uid = (seed.StudyInstanceUID, seed.SeriesInstanceUID)
        multi = int(getattr(seed, "NumberOfFrames", 1)) > 1
        candidates = [path] if multi else path.parent.iterdir()
        planes = []
        seen = set()
        shape = int(seed.Rows), int(seed.Columns)
        orientation = spacing = None
        for p in candidates:
            if p.is_symlink() or not p.is_file() or p.name.endswith(".json"):
                continue
            try:
                ds = seed if p == path else dicom.dcmread(p, stop_before_pixels=True)
            except InvalidDicomError:
                continue
            if (getattr(ds,"StudyInstanceUID",None),getattr(ds,"SeriesInstanceUID",None)) != uid:
                continue
            if ds.SOPInstanceUID in seen:
                raise ValueError("Duplicate instance in series.")
            seen.add(ds.SOPInstanceUID)
            require((int(ds.Rows), int(ds.Columns)) == shape and ds.SamplesPerPixel == 1 and
                    ds.PhotometricInterpretation in ("MONOCHROME1", "MONOCHROME2"),
                    "Expected consistent monochrome CT or MR slices.")
            require(getattr(ds,"FrameOfReferenceUID",None)==getattr(seed,"FrameOfReferenceUID",None)
                    and seed.PhotometricInterpretation == ds.PhotometricInterpretation, "Incompatible slice geometry.")
            count = int(getattr(ds, "NumberOfFrames", 1))
            require(multi or count == 1, "Inconsistent single and multi-frame series.")
            for i in range(count):
                fg = ds.PerFrameFunctionalGroupsSequence[i] if hasattr(ds,"PerFrameFunctionalGroupsSequence") else None
                def get(sequence, name, default=None):
                    return geometry(ds, fg, sequence+"Sequence", name, default)
                orient = np.asarray(get("PlaneOrientation","ImageOrientationPatient"), float)
                scale = np.asarray(get("PixelMeasures","PixelSpacing"), float)
                pos = np.asarray(get("PlanePosition","ImagePositionPatient"), float)
                require(orient.shape==(6,) and scale.shape==(2,) and np.isfinite(scale).all() and
                        (scale>0).all() and pos.shape==(3,) and np.isfinite(pos).all(),
                        "Missing orientation, position or pixel spacing.")
                if orientation is None:
                    orientation, spacing = orient, scale
                    normal = np.cross(orient[:3], orient[3:])
                require(np.allclose(orient, orientation, atol=1e-4) and np.allclose(scale, spacing),
                        "Inconsistent plane orientation or pixel spacing.")
                if multi and fg is None:
                    dz = float(get("PixelMeasures","SpacingBetweenSlices",0))
                    require(dz>0, "No multi-frame slice positions or spacing.")
                    pos = pos + normal*dz*i
                slope = float(get("PixelValueTransformation","RescaleSlope",1))
                bias = float(get("PixelValueTransformation","RescaleIntercept",0))
                require(np.isfinite([slope,bias]).all(), "Invalid DICOM rescale.")
                planes.append((float(pos@normal), pos, p, ds.SOPInstanceUID, i, slope, bias))
        require(planes, "No image planes found.")
        planes.sort(key=lambda row: row[0])
        coords = np.array([r[0] for r in planes])
        dz = float(np.median(np.diff(coords))) if len(coords)>1 else float(getattr(seed,"SliceThickness",1) or 1)
        require(np.isfinite(dz) and dz>0 and np.allclose(np.diff(coords), dz, atol=max(.01,.005*dz))
                and all(np.allclose(r[1]-planes[0][1], normal*(r[0]-coords[0]),atol=.05) for r in planes),
                "Duplicate, tilted or irregular planes. Select a uniformly spaced spatial series.")
        basis = np.stack((normal,orientation[3:],orientation[:3]))
        require(np.allclose(basis@basis.T,np.eye(3),atol=.001), "Invalid orientation.")
        self.cardinal = np.allclose(basis, basis.round(), atol=.01)
        self.anchor = planes[0][2]
        key = hashlib.sha256()
        arr = np.empty((len(planes),*shape), dtype=np.float32)
        for z, (_, _, p, sop, frame, slope, bias) in enumerate(planes):
            key.update(f"{sop}:{frame}\n".encode())
            arr[z] = dicom.pixels.pixel_array(p, index=frame).astype("f")*slope+bias
            key.update(arr[z])
        self.identity = key.hexdigest()
        sizes = np.array([dz,*spacing])
        if self.cardinal:
            axes = np.argmax(abs(basis),axis=0)[::-1]
            arr = arr.transpose(axes)
            sizes = sizes[axes]
            for i, axis in enumerate(axes):
                if basis[axis,2-i]<0:
                    arr = np.flip(arr,axis=i)
        self.data = arr
        self.xyz = (np.array(arr.shape[::-1])//2).tolist()
        self.spacing = sizes
        self.inverse = seed.PhotometricInterpretation == "MONOCHROME1"
        def initial(field, default):
            value = getattr(seed,field,default)
            return float(value[0] if isinstance(value,dicom.multival.MultiValue) else value)
        self.center = initial("WindowCenter", (float(arr.min())+float(arr.max()))/2)
        self.width = max(1.,initial("WindowWidth", float(arr.max())-float(arr.min())))
        self.dims = len(arr), self.center, self.width
        self.preview = None

    def grey(self, a):
        image = np.clip((a-self.center)*(255/self.width)+127.5,0,255).astype("uint8")
        return Image.fromarray(255-image if self.inverse else image)

    def projection(self, yaw, pitch):
        # Sample an isotropic grid for a maximum-intensity projection, not a surface mesh.
        if self.preview is None:
            dims = np.array(self.data.shape)
            lengths = dims*self.spacing
            shape = np.maximum(1,np.rint(144*lengths/max(lengths)).astype(int))
            axes = [np.linspace(0,n-1,m).round().astype(int) for n,m in zip(dims,shape)]
            self.preview = self.data[np.ix_(*axes)]
        vol = self.preview
        z,y,x = np.array(vol.shape)//2
        u,v = np.meshgrid(np.arange(-112,112,dtype="f"),np.arange(-112,112,dtype="f"))
        s,c = np.sin(yaw), np.cos(yaw)
        a,b = np.sin(pitch), np.cos(pitch)
        image = np.full_like(u,-np.inf)
        for w in range(-126,127):
            depth = w*b-v*a
            ix = np.rint(c*u+s*depth+x).astype(int)
            iy = np.rint(c*depth-s*u+y).astype(int)
            iz = np.rint(v*b+w*a+z).astype(int)
            ok = (ix>=0)&(ix<vol.shape[2])&(iy>=0)&(iy<vol.shape[1])&(iz>=0)&(iz<vol.shape[0])
            image[ok] = np.maximum(image[ok],vol[iz[ok],iy[ok],ix[ok]])
        return self.grey(image)
