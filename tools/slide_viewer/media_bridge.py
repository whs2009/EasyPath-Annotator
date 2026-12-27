"""Native desktop media window: frame, waveform, MPR and table callbacks."""
import ctypes as C
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from media_data import Movie, Volume, Table, Signals, Notes, digest, require

ACCENT = "#36d9b0"
HIGHLIGHT = "#fbc261"


class Workspace:
    def __init__(self, editable):
        self.editable = editable
        self.data = None
        self.font = ImageFont.load_default(size=14)

    def close(self):
        if isinstance(self.data, Movie):
            self.data.close()
        self.data = None

    def open(self, path, kind, sheet=0):
        self.close()
        path = Path(path).resolve(strict=True)
        self.kind = kind
        if kind == "dicom":
            self.data = Volume(path)
            path, key = self.data.anchor, self.data.identity
        else:
            key = digest(path)
            if kind == "table":
                self.data = Table(path, sheet)
                if sheet:
                    kind += f"-sheet{sheet+1}"
            else:
                self.data = {"movie": Movie, "signal": Signals}[kind](path)
        self.notes = Notes(path, kind, key, self.editable)
        self.rects = {}
        return self.data.dims

    def paint(self, a):
        w, h, index, mpr = map(int, a[:4])
        require(w > 0 and h > 0 and w*h <= 33554432, "Invalid viewport size.")
        screen = Image.new("RGB", (w,h), "#12191d")
        draw = ImageDraw.Draw(screen)
        self.rects.clear()
        data = self.data
        if self.kind == "signal":
            self.signal(draw, w, h, a[2], a[4], int(a[5]))
            return screen
        if self.kind == "movie":
            frame, a[10] = data.image(index)
            self.fit(screen, frame, 0,0,w,h,0)
        else:
            data.center, data.width = a[6], max(.01,a[7])
            x,y,_ = data.xyz
            data.xyz[2] = index
            dz,dy,dx = data.spacing
            if not mpr:
                self.fit(screen, data.grey(data.data[index]), 0,0,w,h,0,dx/dy)
            else:
                require(len(data.data)>1, "At least two slices are required for 3D.")
                vw,vh = w//2,h//2
                panes = (data.data[index],data.data[:,y,:],data.data[:,:,x])
                names = ("Axial","Coronal","Sagittal") if data.cardinal else ("Source","Row plane","Column plane")
                for j, (arr,aspect) in enumerate(zip(panes,(dx/dy,dx/dz,dy/dz))):
                    left,top = (j%2)*vw,(j//2)*vh
                    self.fit(screen, data.grey(arr),left,top+23,vw,vh-24,j,aspect)
                    ox,oy,pw,ph = self.rects[j]
                    u,v = ((x,y),(x,index),(y,index))[j]
                    px,py = ox+(u+.5)*pw/arr.shape[1], oy+(v+.5)*ph/arr.shape[0]
                    draw.line((px,oy,px,oy+ph),fill=ACCENT)
                    draw.line((ox,py,ox+pw,py),fill=HIGHLIGHT)
                    draw.text((left+6,top+2),f"{names[j]}  {1+(index,y,x)[j]}",font=self.font,fill="white")
                angles = tuple(map(math.radians,a[8:10]))
                key = (angles,data.center,data.width)
                if getattr(data,"last_key",None)!=key:
                    data.proj = data.projection(*angles)
                    data.last_key = key
                self.fit(screen,data.proj,vw,vh+23,vw,vh-24,3)
                draw.text((vw+6,vh+2),"3D volume   /   maximum intensity",font=self.font,fill="white")
                draw.line((vw,0,vw,h),fill="#42525d")
                draw.line((0,vh,w,vh),fill="#42525d")
        ox,oy,pw,ph = self.rects[0]
        for k, label in self.notes.current.items():
            if k.startswith(f"point:{index}:"):
                _,_,ux,uy = k.split(":")
                px,py = ox+pw*float(ux), oy+ph*float(uy)
                draw.ellipse((px-5,py-5,px+5,py+5),outline="black",fill=HIGHLIGHT)
                draw.text((px+7,py-8),label,fill="white",stroke_width=2,stroke_fill="black",font=self.font)
        return screen

    def fit(self, screen, img, left, top, w, h, pane, aspect=1):
        ratio = img.width*aspect/img.height
        dx,dy = max(1,round(min(w,h*ratio))),max(1,round(min(h,w/ratio)))
        x,y = left+(w-dx)//2,top+(h-dy)//2
        self.rects[pane] = (x,y,dx,dy)
        screen.paste(img.resize((dx,dy),Image.Resampling.BILINEAR),(x,y))

    def signal(self, draw, w, h, start, span, first):
        data = self.data
        n = max(1,min(8,len(data.channels)-first))
        x0, x1 = 150,w-18
        width = x1-x0
        row = (h-36)/n
        self.rects[0] = x0,0,width,h-36
        for k in range(6):
            x = x0+width*k/5
            draw.line((x,0,x,h-36),fill="#354750")
            draw.text((x-18,h-26),f"{start+span*k/5:.3g}s",font=self.font,fill="white")
        for key,label in self.notes.current.items():
            if key.startswith("span:"):
                u,v = [x0+width*(float(t)-start)/span for t in key.split(":")[1:]]
                if v>=x0 and u<=x1:
                    left=max(u,x0)
                    draw.rectangle((left,0,min(v,x1),h-36),fill="#564124")
                    draw.text((left+3,1),label,font=self.font,fill=HIGHLIGHT)
        for j in range(n):
            i = first+j
            top = j*row
            draw.line((0,top,w,top),fill="#354750")
            draw.text((8,top+6),data.channels[i][0][:19],font=self.font,fill="white")
            ext = data.envelope(i,start,span,width)
            ok = np.isfinite(ext[:,0])
            if not ok.any():
                continue
            low,high = ext[ok,0].min(),ext[ok,1].max()
            draw.text((8,top+25),f"{low:.3g} .. {high:.3g}",fill=ACCENT,font=self.font)
            ys = top+.9*row-(ext-low)*(.78*row/max(high-low,1e-12))
            last = None
            for x in np.flatnonzero(ok):
                y,z = ys[x]
                point = (x0+x,y)
                if last:
                    draw.line((last,point),fill=ACCENT)
                draw.line((x0+x,y,x0+x,z),fill=ACCENT)
                last = x0+x,z

    def click(self, args, label):
        x,y,index,mode,right = args[:5]
        for pane,(ox,oy,w,h) in self.rects.items():
            u,v = (x-ox)/w,(y-oy)/h
            if not (0<=u<1 and 0<=v<1):
                continue
            if self.kind=="signal":
                require(ox<=right<=ox+w, "Drag inside the waveform.")
                begin,end = sorted((u,(right-ox)/w))
                require(end>begin, "Drag across a time interval.")
                key = f"span:{index+begin*args[5]:.12g}:{index+end*args[5]:.12g}"
            elif mode:
                if pane==3:
                    return
                zcount,ycount,xcount = self.data.data.shape
                axes = ((0,1),(0,2),(1,2))[pane]
                for axis, pos in zip(axes,(u,v)):
                    self.data.xyz[axis]=int(pos*(xcount,ycount,zcount)[axis])
                args[2]=self.data.xyz[2]
                return
            else:
                key = f"point:{int(index)}:{u:.9f}:{v:.9f}"
            require(label.strip(), "Enter an annotation label first.")
            self.notes.change(key,label.strip())
            return

    def command(self, cmd, s, a):
        if cmd == "close":
            self.close()
            return
        if cmd.startswith("open-"):
            dims = self.open(s,cmd[5:],int(a[0]))
            a[:len(dims)] = dims
            return
        n = self.notes
        if cmd=="state":
            a[0:4] = n.current!=n.saved,bool(n.undo),bool(n.redo),len(n.current)
            if self.kind=="table":
                return ""
            if self.kind!="signal":
                return n.current.get(f"frame:{int(a[4])}","")
        elif cmd=="save":
            n.save()
        elif cmd in ("undo","redo"):
            n.step(cmd=="undo")
        elif cmd=="find":
            rows, cols = self.data.dims
            start = int(a[0])+1
            a[0] = -1
            query = s.casefold()
            for i in range(rows*cols):
                row, col = divmod((i+start)%(rows*cols),cols)
                if query in self.data.cell(n,row,col).casefold():
                    a[:3] = row*cols+col,row,col
                    break
        elif cmd=="cell":
            return self.data.cell(n,int(a[0]),int(a[1]))
        elif cmd=="edit":
            r,c = map(int,a[:2])
            n.change(f"{r}:{c}",None if s==self.data.data[r][c] else s)
        elif cmd=="frame":
            n.change(f"frame:{int(a[0])}",s or None)
        elif cmd=="click":
            self.click(a,s)
        elif cmd=="note":
            key = list(n.current)[int(a[0])]
            return key+"  "+n.current[key]
        elif cmd=="delete":
            n.change(list(n.current)[int(a[0])],None)


def register(ui, editable, text):
    space = Workspace(editable)
    cb_type = C.CFUNCTYPE(C.c_int,C.c_char_p,C.c_char_p,C.POINTER(C.c_double),C.c_void_p,C.c_int)
    @cb_type
    def handle(command, value, args, dst, size):
        try:
            cmd = command.decode()
            a = np.ctypeslib.as_array(args,shape=(16,))
            if cmd=="render":
                pixels = space.paint(a).tobytes()
                require(len(pixels)==size,"Invalid output buffer.")
                C.memmove(dst,pixels,size)
            else:
                message = space.command(cmd,value.decode(),a) or ""
                require(len(message.encode())<size, "Text exceeds the editor limit.")
                text(dst,size,message)
            return 0
        except Exception as e:
            text(dst,size,str(e) or type(e).__name__)
            return 1
    ui.media_register.argtypes=[cb_type]
    ui.media_register.restype=None
    ui.media_register(handle)
    return handle
