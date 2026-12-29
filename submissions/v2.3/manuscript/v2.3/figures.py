"""Render service and journal data as independent TikZ figures."""
import json
from pathlib import Path
import numpy as np
from regimes import H, SERVICE, honest, uniform_sum

root=Path(__file__).parent
header=r"""\documentclass[tikz,border=3pt]{standalone}
\usepackage{helvet}
\begin{document}
\definecolor{ink}{HTML}{15283B}
\definecolor{tealx}{HTML}{006F68}
\definecolor{rust}{HTML}{B74724}
\begin{tikzpicture}[font=\sffamily\footnotesize,text=ink]
"""
end=r'\end{tikzpicture}\end{document}'
def service():
    out=[header]
    for k,(title,xlabel,xmax) in enumerate([
        ('(a) Delayed presentation','Presentation time (ms)',250),
        ('(b) Processing cost','Time per qubit (ms)',.12)]):
        out.append(fr'\begin{{scope}}[xshift={8.8*k}cm]')
        out.append(fr'\node[anchor=west,font=\sffamily\bfseries\small] at (0,4.6) {{{title}}};')
        for t in (0,20,40,60,80,100):
            out.append(fr'\draw[black!14] (0,{t*.04})--(7,{t*.04});\node[left] at (0,{t*.04}) {{{t}}};')
        for t in np.linspace(0,xmax,7 if k else 6):
            x=7*t/xmax
            label = f"{t:.2f}" if k and t else f"{t:g}"
            out.append(fr'\node[below] at ({x},0) {{{label}}};')
        out.append(fr'\node at (3.5,-.72) {{{xlabel}}};')
        out.append(r'\draw (0,4)--(0,0)--(7,0);')
        if k:
            out.append(r'\draw[black!45,dotted] (1.16667,0)--(1.16667,4);')
        for n,ph,col in [(2048,H,'rust'),(384,honest(384,54,6,.1,.01),'tealx')]:
            t=np.linspace(0,xmax,251)
            y=4*SERVICE*ph*uniform_sum(214-(t*n if k else t+.02*n),(100,50,4))
            coords=' '.join(f'({x:.4f},{v:.5f})' for x,v in zip(7*t/xmax,y))
            style='dashed' if n==384 else 'solid'
            out.append(fr'\draw[{col},very thick,{style}] plot coordinates {{{coords}}};')
        out.append(r'\end{scope}')
    out.append(r"""\node[rotate=90] at (-1.05,2) {Start probability (\%)};
\draw[very thick,rust] (3.2,-1.24)--(4.05,-1.24);
\node[right] at (4.1,-1.24) {Profile 1 (2,048)};
\draw[very thick,tealx,dashed] (8.8,-1.24)--(9.65,-1.24);
\node[right] at (9.7,-1.24) {Complementary (384)};""")
    return '\n'.join(out+[end])

def persistence():
    data=json.loads((root/'persistence.json').read_text())
    out=[header,r"""
\node[anchor=west,font=\sffamily\small\bfseries] at (0,4.7) {(a) FCC deadline misses};
\node[anchor=west,font=\sffamily\small\bfseries] at (5.5,4.7) {(b) Signed host replay};
\node[anchor=west,font=\sffamily\small\bfseries] at (13,4.7) {(c) Serial timing model};
\foreach \y in {0,1,2,3,4}{
\node[left] at (0,\y) {\y};
\draw[black!15] (0,\y)--(4,\y);}
\fill[rust] (2.42,0) rectangle (3.58,4);
\draw[tealx,very thick] (.42,0)--(1.58,0);
\node at (1,.35) {0/200};
\node[white] at (3,3.65) {4/200};
\node[below] at (1,0) {Preemptive};
\node[below] at (3,0) {40 ms block};
\node[anchor=west] at (13,3.9) {Detection and command path};
\foreach \x/\lab in {0/0,2.5/100,3.75/150,4.5/180}{
\draw[black!30] (13+\x,1.4)--(13+\x,3.45);
\node at (13+\x,1.1) {\lab};}
\foreach \y in {1.7,2.8}{
\fill[ink!78] (13,\y) rectangle ++(2.5,.5);
\fill[tealx] (15.5,\y) rectangle ++(1.25,.5);}
\fill[rust] (16.75,1.7) rectangle ++(.75,.5);
\node[anchor=west] at (13,.52) {Elapsed time (ms)};
\node[anchor=west,rust] at (13,-.08) {Extra serial allowance: 30 ms};
""".replace('allowance: 30','allowance of 30')]
    def x(v):
        return 7.46+1.68*np.log10(v/.1)
    for v in (.1,1,10,100):
        out.append(fr'\draw[black!15] ({x(v)},.6)--({x(v)},4.14);\node at ({x(v)},.32) {{{v:g}}};')
    for i,k in enumerate(('wall_commit_ms','wall_first_effect_rejection_ms')):
        for f,col in enumerate(('tealx','rust')):
            vals=[r[k] for r in data['rows'] if r['fullfsync']==f]
            assert len(vals)==36
            a,b,c,d,e=x(np.percentile(vals,[0,25,50,75,100]))
            y=3.8-i*1.92-f*.79
            lab=['Commit','Refusal'][i]+' '+['off','on'][f]
            out.append(fr"""\node[anchor=east] at (7.42,{y}) {{{lab}}};
\draw[{col},thick] ({a},{y})--({e},{y});
\filldraw[fill={col}!20,draw={col}] ({b},{y-.19}) rectangle ({d},{y+.19});
\draw[{col},thick] ({c},{y-.2})--({c},{y+.2});
\foreach \z in {{{a},{e}}}{{\draw[{col},thick] (\z,{y-.10})--(\z,{y+.10});}}
\node[anchor=west,{col},font=\sffamily\scriptsize] at ({e+.02},{y}) {{{max(vals):.3f}}};""")
    out.append(r'\node at (9.98,-.18) {Latency (ms, log scale)};')
    return '\n'.join(out+[end])

if __name__=='__main__':
    for name,src in [('service',service()),('faults',persistence())]:
        Path(name+'.tex').write_text(src+'\n')
