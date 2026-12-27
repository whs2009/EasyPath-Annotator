"""Exercise offline readers and the native media dialog on artificial inputs."""
import ctypes as C
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from media_bridge import Workspace
from media_data import digest, Volume


def fixtures(root):
    import av
    import openpyxl
    from pydicom.dataset import FileDataset, FileMetaDataset
    from pydicom.uid import ExplicitVRLittleEndian, CTImageStorage, generate_uid

    csv = root/"readings.csv"
    csv.write_text("time,ECG,EEG\n0,1,5\n0.15,-3,3\n1,2,1\n2.5,4,4\n", encoding="utf-8")
    xlsx = root/"data.xlsx"
    book = openpyxl.Workbook()
    book.active.append(["sample","value"])
    book.active.append(["A",3.5])
    book.save(xlsx)
    book.close()
    edf = root/"wave.edf"
    layout = [(8,"0"),(80,"Test"),(80,"Test"),(8,"01.01.01"),(8,"00.00.00"),(8,"512"),
              (44,""),(8,"1"),(8,"1"),(4,"1"),(16,"Lead"),(80,""),(8,"mV"),
              (8,"-2"),(8,"2"),(8,"-2"),(8,"2"),(80,""),(8,"5"),(32,"")]
    edf.write_bytes("".join(v.ljust(n) for n,v in layout).encode()+np.arange(-2,3,dtype="<i2").tobytes())
    gif = root/"movie.gif"
    frames = [Image.new("RGB",(64,48),color) for color in ("red","green","blue")]
    frames[0].save(gif,save_all=True,append_images=frames[1:],duration=[50,70,90],loop=0)
    mp4 = root/"movie.mp4"
    with av.open(str(mp4), "w") as out:
        vid = out.add_stream("mpeg4", rate=10)
        vid.width,vid.height = 64,48
        for im in frames:
            for p in vid.encode(av.VideoFrame.from_image(im)):
                out.mux(p)
        for p in vid.encode():
            out.mux(p)

    study, series = generate_uid(),generate_uid()
    for i in range(5):
        name = root/f"z{5-i}.dcm"
        meta = FileMetaDataset()
        meta.TransferSyntaxUID = ExplicitVRLittleEndian
        ds = FileDataset(str(name),{},file_meta=meta,preamble=bytes(128))
        ds.SOPClassUID, ds.SOPInstanceUID = CTImageStorage,generate_uid()
        ds.StudyInstanceUID = study
        ds.SeriesInstanceUID = series if i<4 else generate_uid()
        ds.Rows,ds.Columns = 12,16
        ds.PixelSpacing = [1, .75]
        ds.ImageOrientationPatient = [1,0,0,0,1,0]
        ds.ImagePositionPatient = [0,0,i*2]
        ds.SamplesPerPixel = 1
        ds.PhotometricInterpretation = "MONOCHROME2"
        ds.BitsAllocated = ds.BitsStored = 16
        ds.HighBit = 15
        ds.PixelRepresentation = 1
        ds.RescaleSlope,ds.RescaleIntercept = 2,-1000
        ds.PixelData = (np.arange(192,dtype="<i2")+i*200).tobytes()
        ds.save_as(name,enforce_file_format=True)
    return [("table",csv),("table",xlsx),("signal",csv),("signal",edf),
            ("movie",gif),("movie",mp4),("dicom",root/"z3.dcm")]


def run(ui=None, editable=True):
    if ui:
        ui.media_check.argtypes = [C.c_char_p,C.c_char_p,C.c_int]
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        inputs = fixtures(root)
        before = {p:digest(p) for p in root.iterdir()}
        for kind,path in inputs:
            print("Media check:",kind,path.suffix,flush=True)
            w = Workspace(editable)
            dims = w.open(path,kind)
            a = np.zeros(16)
            a[:2] = 780,480
            if kind=="table":
                expected = w.data.cell(w.notes,0,1)
                if editable:
                    w.command("edit","updated",[0,1])
                    assert w.data.cell(w.notes,0,1)=="updated"
                    w.notes.step(True)
                    assert w.data.cell(w.notes,0,1)==expected
                    w.notes.step(False)
            elif kind=="signal":
                a[4]=dims[0]
                assert np.ptp(np.asarray(w.paint(a)))>0
                if path.suffix==".edf":
                    assert np.array_equal(w.data.channels[0][1],[-2,-1,0,1,2])
                if editable:
                    w.click([170,60,0,0,430,dims[0]],"event")
            else:
                if kind=="dicom":
                    assert dims[0]==4 and list(w.data.data[:,0,0])==[-1000,-600,-200,200]
                    a[3]=1
                    a[6:8]=dims[1:]
                    left = np.asarray(w.paint(a))[265:,390:]
                    a[8]=80
                    right = np.asarray(w.paint(a))[265:,390:]
                    assert np.ptp(left)>0 and (left!=right).any()
                    p=[480,140,0,1,0]
                    w.click(p,"")
                    assert 0 < p[2] < 4
                    a[3]=0
                else:
                    assert dims[0]==3
                    assert w.data.image(2)[0].getpixel((5,5))[2]>140
                    assert w.data.image(0)[0].getpixel((5,5))[0]>140
                w.paint(a)
                if editable:
                    w.click([380,230,0,0,0],"mark")
                    w.command("frame","note",a)
            if editable:
                assert w.notes.current and not w.notes.saved
                w.notes.save()
                view = Workspace(False)
                view.open(path,kind)
                assert view.notes.current==w.notes.current
                try:
                    view.notes.change("should-fail","test")
                except ValueError:
                    pass
                else:
                    raise AssertionError("Viewer was writable")
                view.close()
            w.close()
            if ui and ui.media_check(kind.encode(),str(path).encode(),int(editable)):
                raise AssertionError("Native media dialog failed")
        assert all(digest(p)==h for p,h in before.items())
        import pydicom
        path=root/"z4.dcm"
        bad=pydicom.dcmread(path)
        bad.ImagePositionPatient=[0,0,3]
        bad.save_as(path)
        try:
            Volume(path)
        except ValueError as e:
            assert "irregular" in str(e)
        else:
            raise AssertionError("Invalid geometry accepted")
        print("Offline media checks passed",flush=True)


if __name__=="__main__":
    run()
