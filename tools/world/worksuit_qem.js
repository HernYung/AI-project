// 이차 오차로 삼각형 줄이기. node worksuit_qem.js 입력.bin 출력.bin   (worksuit_lod.py가 부른다)
// 입력: i32 조각 수, 조각마다 i32 점 수, 삼각형 수, 목표 수, f32 오차(m), 점 f32×3, 삼각형 i32×3. 출력도 같은 꼴(점 수, 삼각형 수, 점, 삼각형)
const fs = require("fs"), b = fs.readFileSync(process.argv[2]); let o = 0; const I = () => (o += 4, b.readInt32LE(o - 4)), Fl = () => (o += 4, b.readFloatLE(o - 4)); const out = [];
const wi = (...a) => { const q = Buffer.alloc(4 * a.length); a.forEach((v, i) => q.writeInt32LE(v, 4 * i)); out.push(q); };
function simp(P, T, target, tol) {
  let nv = P.length / 3, nt = T.length / 3; const Q = new Float64Array(nv * 10), dead = new Uint8Array(nt), N = new Float64Array(nt * 3);
  const adj = Array.from({ length: nv }, () => []); for (let t = 0; t < nt; t++) for (let k = 0; k < 3; k++) adj[T[3 * t + k]].push(t);
  const nrm = (a, c, d) => { const ux = P[3*c]-P[3*a], uy = P[3*c+1]-P[3*a+1], uz = P[3*c+2]-P[3*a+2], vx = P[3*d]-P[3*a], vy = P[3*d+1]-P[3*a+1], vz = P[3*d+2]-P[3*a+2]; return [uy*vz-uz*vy, uz*vx-ux*vz, ux*vy-uy*vx]; };
  const addQ = (v, a, c, d, e, w) => { const i = v * 10; Q[i]+=w*a*a; Q[i+1]+=w*a*c; Q[i+2]+=w*a*d; Q[i+3]+=w*a*e; Q[i+4]+=w*c*c; Q[i+5]+=w*c*d; Q[i+6]+=w*c*e; Q[i+7]+=w*d*d; Q[i+8]+=w*d*e; Q[i+9]+=w*e*e; };
  const W = new Float64Array(nv);
  for (let t = 0; t < nt; t++) { const a = T[3*t], c = T[3*t+1], d = T[3*t+2]; let [x, y, z] = nrm(a, c, d); const l = Math.hypot(x, y, z); if (l < 1e-16) continue; x/=l; y/=l; z/=l; N[3*t]=x; N[3*t+1]=y; N[3*t+2]=z; const e = -(x*P[3*a]+y*P[3*a+1]+z*P[3*a+2]); for (const v of [a, c, d]) { addQ(v, x, y, z, e, l); W[v] += l; } }
  const cost = (i, j, x, y, z) => { const p = i*10, q = j*10, g = k => Q[p+k]+Q[q+k]; return (g(0)*x*x+2*g(1)*x*y+2*g(2)*x*z+2*g(3)*x+g(4)*y*y+2*g(5)*y*z+2*g(6)*y+g(7)*z*z+2*g(8)*z+g(9)) / (W[i]+W[j]+1e-30); };
  const R = [0,0,0]; const best = (i, j) => {
    const p = i*10, q = j*10, g = k => Q[p+k]+Q[q+k], a=g(0),B=g(1),c=g(2),d=g(4),e=g(5),f=g(7),x=-g(3),y=-g(6),z=-g(8), D=a*(d*f-e*e)-B*(B*f-e*c)+c*(B*e-d*c), w=W[i]+W[j]; const mx=(P[3*i]+P[3*j])/2,my=(P[3*i+1]+P[3*j+1])/2,mz=(P[3*i+2]+P[3*j+2])/2;
    if (Math.abs(D) > 1e-5*w*w*w) { const X=(x*(d*f-e*e)-B*(y*f-e*z)+c*(y*e-d*z))/D, Y=(a*(y*f-e*z)-x*(B*f-e*c)+c*(B*z-y*c))/D, Z=(a*(d*z-y*e)-B*(B*z-y*c)+x*(B*e-d*c))/D, L=Math.hypot(P[3*i]-P[3*j],P[3*i+1]-P[3*j+1],P[3*i+2]-P[3*j+2]); if (Math.hypot(X-mx,Y-my,Z-mz) < 2*L) { R[0]=X;R[1]=Y;R[2]=Z; return Math.abs(cost(i,j,X,Y,Z)); } }
    let m = 1e30; for (const [X,Y,Z] of [[mx,my,mz],[P[3*i],P[3*i+1],P[3*i+2]],[P[3*j],P[3*j+1],P[3*j+2]]]) { const k = Math.abs(cost(i,j,X,Y,Z)); if (k < m) { m = k; R[0]=X;R[1]=Y;R[2]=Z; } } return m; };
  // 더미
  const ver = new Int32Array(nv); let hk = new Float64Array(1 << 20), hi = new Int32Array(1 << 20), hj = new Int32Array(1 << 20), hv = new Int32Array(1 << 20), hn = 0;
  const grow = () => { const n = hk.length * 2, g = (C, a) => { const q = new C(n); q.set(a); return q; }; hk = g(Float64Array, hk); hi = g(Int32Array, hi); hj = g(Int32Array, hj); hv = g(Int32Array, hv); };
  const push = (k, i, j) => { if (hn >= hk.length) grow(); const v = ver[i] + ver[j]; let c = hn++; while (c > 0) { const p = (c - 1) >> 1; if (hk[p] <= k) break; hk[c]=hk[p];hi[c]=hi[p];hj[c]=hj[p];hv[c]=hv[p]; c = p; } hk[c]=k;hi[c]=i;hj[c]=j;hv[c]=v; };
  const pop = () => { const r = [hk[0],hi[0],hj[0],hv[0]]; hn--; const k=hk[hn],i=hi[hn],j=hj[hn],v=hv[hn]; let c = 0; for (;;) { let q = 2*c+1; if (q >= hn) break; if (q+1 < hn && hk[q+1] < hk[q]) q++; if (hk[q] >= k) break; hk[c]=hk[q];hi[c]=hi[q];hj[c]=hj[q];hv[c]=hv[q]; c = q; } hk[c]=k;hi[c]=i;hj[c]=j;hv[c]=v; return r; };
  const len2 = (i, j) => (P[3*i]-P[3*j])**2+(P[3*i+1]-P[3*j+1])**2+(P[3*i+2]-P[3*j+2])**2; const E = (i, j) => push(best(i, j) + 1e-7 * len2(i, j), i, j);
  for (let t = 0; t < nt; t++) for (let k = 0; k < 3; k++) { const a = T[3*t+k], c = T[3*t+(k+1)%3]; if (a < c) E(a, c); }
  let live = nt; const t2 = tol * tol, gone = new Uint8Array(nv); let mark = new Int32Array(nv), stamp = 0;
  while (hn && live > target) {
    const [k, i, j, v] = pop(); if (k > t2) break; if (gone[i] || gone[j] || ver[i] + ver[j] !== v) continue; best(i, j); const X=R[0], Y=R[1], Z=R[2];
    stamp++; for (const t of adj[i]) if (!dead[t]) for (let q = 0; q < 3; q++) mark[T[3*t+q]] = stamp; let sh = 0; const s2 = stamp + 1; for (const t of adj[j]) if (!dead[t]) for (let q = 0; q < 3; q++) { const u = T[3*t+q]; if (mark[u] === stamp && u !== i && u !== j) { sh++; mark[u] = s2; } } stamp = s2; if (sh > 2) continue;
    let bad = false; for (const [a, c] of [[i, j], [j, i]]) { for (const t of adj[a]) { if (dead[t]) continue; const A = T[3*t], B = T[3*t+1], C = T[3*t+2]; if (A === c || B === c || C === c) continue; const s = [P[3*a],P[3*a+1],P[3*a+2]]; P[3*a]=X;P[3*a+1]=Y;P[3*a+2]=Z; const n = nrm(A, B, C), l = Math.hypot(...n); P[3*a]=s[0];P[3*a+1]=s[1];P[3*a+2]=s[2]; const e = Math.max(len2(A,B),len2(B,C),len2(A,C)); if (l < 1e-13 || (n[0]*N[3*t]+n[1]*N[3*t+1]+n[2]*N[3*t+2]) < .35*l) { bad = true; break; } } if (bad) break; }
    if (bad) continue; P[3*i]=X;P[3*i+1]=Y;P[3*i+2]=Z; for (let q = 0; q < 10; q++) Q[i*10+q] += Q[j*10+q]; W[i] += W[j]; gone[j] = 1; ver[i]++;
    for (const t of adj[j]) { if (dead[t]) continue; let h = false; for (let q = 0; q < 3; q++) if (T[3*t+q] === i) h = true; if (h) { dead[t] = 1; live--; } else { for (let q = 0; q < 3; q++) if (T[3*t+q] === j) T[3*t+q] = i; adj[i].push(t); } }
    adj[j] = []; adj[i] = adj[i].filter(t => !dead[t]); const nb = new Set(); for (const t of adj[i]) { const n = nrm(T[3*t],T[3*t+1],T[3*t+2]), l = Math.hypot(...n)+1e-30; N[3*t]=n[0]/l;N[3*t+1]=n[1]/l;N[3*t+2]=n[2]/l; for (let q = 0; q < 3; q++) if (T[3*t+q] !== i) nb.add(T[3*t+q]); } for (const u of nb) E(i, u);
  }
  const m = new Int32Array(nv).fill(-1); let c = 0; const V = [], F = []; for (let t = 0; t < nt; t++) if (!dead[t]) for (let q = 0; q < 3; q++) { const u = T[3*t+q]; if (m[u] < 0) { m[u] = c++; V.push(P[3*u],P[3*u+1],P[3*u+2]); } F.push(m[u]); } return [new Float32Array(V), new Int32Array(F)];
}
const n = I(); for (let k = 0; k < n; k++) { const nv = I(), nt = I(), tg = I(), tol = Fl(), P = new Float64Array(nv * 3), T = new Int32Array(nt * 3); for (let i = 0; i < nv * 3; i++) P[i] = Fl(); for (let i = 0; i < nt * 3; i++) T[i] = I(); const [V, F] = simp(P, T, tg, tol); wi(V.length / 3, F.length / 3); out.push(Buffer.from(V.buffer), Buffer.from(F.buffer)); }
fs.writeFileSync(process.argv[3], Buffer.concat(out));
