"""Konuşma sahnesinde sağ öndeki dinleyiciyi karanlık siluete çevirir (dönem dışı yaka/kıyafet görünmesin): siluet.py GIRDI CIKTI"""
import sys,cv2,numpy as np,subprocess as s
a,b=sys.argv[1:3]
v=cv2.VideoCapture(a);W,H=int(v.get(3)),int(v.get(4));f=v.get(5)
p=np.array([(.80,-.1),(.80,.35),(.84,.5),(.79,.66),(.68,.84),(.62,1.1),(1.1,1.1),(1.1,-.1)])*[W,H]
m=np.zeros((H,W),np.uint8);cv2.fillPoly(m,[p.astype(np.int32)],255)
m=cv2.GaussianBlur(m,(0,0),W*.012).astype(np.float32)[...,None]/255*.74
e=s.Popen(f"ffmpeg -v error -y -f rawvideo -pix_fmt bgr24 -s {W}x{H} -r {f} -i - -i {a} -map 0:v -map 1:a? -c:v libx264 -crf 12 -pix_fmt yuv420p -c:a copy {b}".split(),stdin=s.PIPE)
while 1:
  o,k=v.read()
  if not o:break
  e.stdin.write((k*(1-m)).astype(np.uint8).tobytes())
e.stdin.close();e.wait();print("ok",W,H,f)
