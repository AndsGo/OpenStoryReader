"""Original Paper Harbour edition. Generate into a NEW review directory only."""
import ctypes as c
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pymupdf as pdf

BOOKS = [
    ('Pip Sets Sail', 'single', ['Pip sets sail.', 'The wind fills the sail.', 'Pip finds a friend.']),
    ('The Night Train', 'horizontal', ['What can you see? A red train.',
                                       'What can you see? A green light.',
                                       'We are home.', 'Good night!']),
    ('Lantern Steps', 'vertical', ['One lamp wakes.', 'Two lamps glow.',
                                   'Three lamps dance.', 'Four lamps guide us home.']),
]
ink = '19364A'


def scene(page, number, step, x, y, w, h, text):
    def pt(a, b):
        return x+w*a/100, y+h*b/100

    def rgb(code):
        return tuple(v/255 for v in bytes.fromhex(code))

    def box(a,b,d,e,color):
        page.draw_rect((*pt(a,b),*pt(d,e)), color=None, fill=rgb(color))

    def oval(a,b,r,s,color):
        page.draw_oval((*pt(a-r,b-s),*pt(a+r,b+s)), color=None, fill=rgb(color))

    def shape(points, color):
        page.draw_polyline([pt(a,b) for a,b in points], color=None, fill=rgb(color))

    dark = number == 3 or (number == 2 and step >= 2)
    box(4,5,96,70,'203453' if dark else 'D6EFE9')
    oval(78,18,7,7*w/h,'FFE294')
    if dark:
        oval(75,16,7,7*w/h,'203453')
        for i in range(11):
            oval(10+i*5,10+(i*13)%16,.6,.6*w/h,'FFF4C8')
    else:
        for a,b in [(20,17),(27,15),(33,17),(58,23),(64,22)]:
            oval(a,b,6,2.8,'FFFFFF')
    if number == 1:
        for j,color in enumerate(['6EC6C7','349DAC','257D99']):
            box(4,51+j*6,96,58+j*6,color)
            for i in range(4):
                oval(16+i*21+j*2,54+j*6,5,.55,'B8EAE4')
        def boat(a,b,size,sail):
            box(a-1,b-size,a+1,b,ink)
            shape([(a+1,b-size),(a+size*.66,b-3),(a+1,b-3)],sail)
            shape([(a-1,b-size*.78),(a-size*.54,b-3),(a-1,b-3)],'FFF8DE')
            shape([(a-size*.75,b),(a+size*.75,b),(a+size*.49,b+6),(a-size*.45,b+6)],ink)
            oval(a,b+2.8,1.5,1.5,'FFCF63')
        boat([33,47,34][step],50,[23,32,30][step],'F2644C')
        if step == 2:
            boat(72,55,21,'FFCC53')
    elif number == 2:
        box(4,54,96,70,'538779' if not dark else ink)
        box(4,56,96,58,'F5D49B')
        for a in range(8,95,9):
            box(a,58,a+4,60,'B58662')
        if step > 0:
            box(81,32,84,56,ink)
            box(75,22,90,40,ink)
            oval(82.5,31,5,5*w/h,'4EE595' if step<3 else 'FFAA62')
        if step >= 2:
            box(9,34,37,55,'D58962')
            shape([(6,35),(23,24),(40,35)],'F1B36B')
            box(17,39,24,47,'FFE294')
        a = [12,19,31,31][step]
        if step < 3:
            box(a,29,a+20,53,'C83942')
            box(a-2,27,a+22,30,ink)
            box(a+4,32,a+16,41,'FFF7CC')
            box(a+30,32,a+37,42,ink)
            box(a+18,40,a+42,53,'EF544A')
            for i in (8,28,37):
                oval(a+i,53,5,5*w/h,ink)
                oval(a+i,53,2,2*w/h,'F6C367')
        else:
            for a in (47,60,73):
                oval(a,47,2,2*w/h,'FFE294')
    else:
        for j in range(4):
            box(4+j*22,57-j*4,96,70,['365575','416883','4D788C','608998'][j])
        for j in range(step+1):
            a,b=18+20*j,42-4*j
            box(a-1,b,a+1,b+15,ink)
            oval(a,b,8,12,'EC7750')
            oval(a,b,5,11,'FFBD59')
            oval(a,b,2,10,'FFE9A8')
            box(a-4,b-12,a+4,b-10,ink)
            box(a-4,b+10,a+4,b+12,ink)
    lines = text.replace('? ', '?\n').splitlines()
    for i,line in enumerate(lines):
        size = min(w*.063, .86*w/pdf.get_text_length(line,fontname='hebo',fontsize=1))
        length = pdf.get_text_length(line,fontname='hebo',fontsize=size)
        page.insert_text((x+(w-length)/2,y+h*(.84+(i-(len(lines)-1)/2)*.09)),
                         line, fontsize=size, fontname='hebo', color=rgb(ink))


def synth():
    import espeakng_loader
    lib = espeakng_loader.load_library()
    lib.espeak_Info.restype = c.c_char_p
    if lib.espeak_Info(None) != b'1.52.0':
        raise ValueError('Expected eSpeak NG 1.52.0')
    rate = lib.espeak_Initialize(2,0,espeakng_loader.get_data_path().encode(),0)
    if rate != 22050 or lib.espeak_SetVoiceByName(b'en-us'):
        raise ValueError('Cannot initialize en-us')
    chunks = []

    @c.CFUNCTYPE(c.c_int,c.c_void_p,c.c_int,c.c_void_p)
    def capture(samples,count,events):
        if samples:
            chunks.append(c.string_at(samples,2*count))
        return 0

    def say(text):
        lib.espeak_SetSynthCallback(capture)
        chunks.clear()
        raw = text.encode()
        if lib.espeak_Synth(raw,len(raw)+1,0,1,0,4097,None,None):
            raise ValueError('Synthesis failed')
        return b''.join(chunks)
    return say


def write(path, data):
    path.write_bytes((json.dumps(data,indent=2)+'\n').encode())


def generate(root):
    root.mkdir(parents=True,exist_ok=False)
    say = synth()
    for n,(title,layout,lines) in enumerate(BOOKS,1):
        key = f'DEMO-{n:04}'
        folder = root/key
        folder.mkdir()
        w,h = [(500,500),(390,600),(600,390)][n-1]
        cols,rows = 1+int(n==2),1+int(n==3)
        with pdf.open() as doc:
            for i,line in enumerate(lines):
                if i%(cols*rows)==0:
                    page=doc.new_page(width=w*cols,height=h*rows)
                scene(page,n,i,(i%cols)*w,(i%rows)*h,w,h,line)
            doc.set_metadata(dict(title=title,author='OpenStoryReader project',subject='Paper Harbour edition 2'))
            doc.save(folder/'book.pdf',no_new_id=True,deflate=True)
        book=dict(id=key,title=title,series='Paper Harbour',level=str(n),language='en',edition='2',
                  source='OpenStoryReader project / packaging/make_samples.py',layout=layout,pdf='book.pdf')
        if n != 3:
            book['audioSource']='synthetic'
            pcm=bytearray()
            cues={}
            for i,line in enumerate(lines[:3]):
                route=f'page/{i+1}' if n==1 else f'page/{i//2+1}/{i%2}'
                cues[route]=round(len(pcm)/44100,3)
                pcm.extend(say(line))
                pcm.extend(bytes(8820))
            subprocess.run(['ffmpeg','-v','error','-f','s16le','-ar','22050','-ac','1','-i','pipe:0',
                            '-map_metadata','-1','-c:a','libmp3lame','-b:a','64k','-bitexact',
                            str(folder/'narration.mp3')],input=pcm,check=True)
            write(folder/'page-cues.json',dict(cues=cues,
                pdfSha256=hashlib.sha256((folder/'book.pdf').read_bytes()).hexdigest(),
                audioSha256=hashlib.sha256((folder/'narration.mp3').read_bytes()).hexdigest()))
        write(folder/'book.json',book)


if __name__=='__main__':
    generate(Path(sys.argv[1]))
