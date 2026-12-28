"""Generate the paper's vector figure from the independently stored cells."""
from pathlib import Path
import csv

with (Path(__file__).parent/'phase.csv').open() as f:
    data={(r['policy'],int(r['wind']),float(r['p']),int(r['delay_ms'])):
          (float(r['gap_pp']),int(r['cross_ms'])) for r in csv.DictReader(f)}
print(r"""\documentclass[tikz,border=3pt]{standalone}
\usepackage{helvet}
\begin{document}
\begin{tikzpicture}[font=\sffamily\fontsize{7.5}{9}\selectfont]
\definecolor{pos}{HTML}{006B65}
\definecolor{neg}{HTML}{BD542B}
\definecolor{ink}{HTML}{14273C}
\node[rotate=90,text=ink] at (-.78,1.5) {Tailwind (m/s)};""")
compact=[list(map(int,l.split()[-5:])) for l in
         (Path(__file__).parent/'sensitivity.txt').read_text().splitlines()
         if l.startswith('compact ') and 'first positive ms' in l]
for panel,p in enumerate((0,.1)):
    title=['(a) Baseline downlink','(b) Extra 3 s on 10\\% of proofs'][panel]
    print(r'\begin{scope}[xshift='+str(panel*8.3)+r'cm,x=.81cm,y=.60cm,text=ink]')
    print(r'\node[anchor=west,font=\sffamily\bfseries\small] at (-.42,5.98) {'+title+'};')
    print(r'\node at (8.67,5.38) {Ref. (s)};')
    for j,w in enumerate((0,3,5,8,10)):
        for d in range(0,8001,100):
            g,c=data['envelope',w,p,d]
            col='pos' if g>0 else 'neg'
            strength=round(90*min(1,(abs(g)/(22 if g>0 else .62))**.6))
            print(fr'\fill[{col}!{strength}!white] ({max(0,d/1000-.05):.2f},{j+.025}) rectangle ({min(8,d/1000+.052):.3f},{j+.975});')
        print(fr'\node[anchor=east] at (0,{j+.5}) {{{w}}};')
        print(fr'\node at (8.67,{j+.5}) {{{c/1000:.3f}}};')
        print(fr'\draw[ink,very thick] ({c/1000},{j+.025})--({c/1000},{j+.975});')
        print(fr'\fill[white,draw=ink,line width=.7pt] ({c/1000},{j+.5}) circle (2.1pt);')
        cx=compact[panel][j]/1000
        print(fr'\filldraw[fill=yellow!80,draw=ink] ({cx-.056},{j+.67}) rectangle ++(.112,.15);')
    x=data['scalar3',0,p,0][1]/1000
    print(fr'\draw[black,densely dashed,line width=.85pt] ({x},0)--({x},5.08);')
    print(fr'\node at ({x-.2},5.39) {{{x:.3f}}};')
    print(r"""\foreach \t in {0,...,8} {
    \draw[ink] (\t,0)--(\t,-.09);
    \node at (\t,-.33) {\t};
}
\node at (4,-.88) {Signed release delay (s)};
\end{scope}""")
print(r"""\draw[ink,thick] (2.2,-1.03)--(2.85,-1.03);
\fill[white,draw=ink] (2.525,-1.03) circle (2pt);
\node[anchor=west] at (2.9,-1.03) {Reference envelope};
\draw[ink,densely dashed,thick] (8.2,-1.03)--(8.85,-1.03);
\node[anchor=west] at (8.9,-1.03) {Fixed 3 m/s$^2$};
\filldraw[fill=yellow!80,draw=ink] (11.2,-1.08) rectangle ++(.10,.10);
\node[anchor=west] at (11.4,-1.03) {Compact envelope};
\node[anchor=west] at (-.36,-1.59) {Entry difference (pp)};""")
for j,g in enumerate((-.6,-.3,0,1,3,6,10,15,22)):
    strength=round(90*min(1,(abs(g)/(22 if g>0 else .62))**.6))
    col='pos' if g>0 else 'neg'
    x=2.6+j*1.39
    print(fr'\fill[{col}!{strength}!white,draw=black!20] ({x},-1.7) rectangle ++(.42,.25);')
    print(fr'\node[anchor=west] at ({x+.43},-1.58) {{${g:+g}$}};')
print(r'\end{tikzpicture}\end{document}')
