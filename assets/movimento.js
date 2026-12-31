/* Movimento da app.

   Ao abrir o guia ou as prioridades, o troço da curva sai do circuito e pousa no desenho dessa curva. O panorama, o detalhe e a
   consistência aparecem já desenhados, sem linhas a mexer.

   O Dash e o Plotly continuam a fazer todos os cálculos e a desenhar todos os gráficos; aqui só se desenham o circuito e os
   recortes dos cartões (com os números de vistas.cena e vistas.recorte) e se anima a passagem de um estado para o outro.
   Nada disto prende o rato ou o teclado: um clique a meio interrompe a animação. Quem pediu ao sistema para reduzir o
   movimento só vê aparecer e desaparecer.

   Distâncias (s) em metros a contar da meta; posições em píxeis do ecrã, em listas [x0, y0, x1, y1, …]. */
(function () {
  "use strict";

  const COR = { azul: "#2A78D6", laranja: "#EB6834" };
  const VIA = 9;                                    // largura da pista no desenho do circuito
  const N = 240;                                    // troços em que se parte cada linha que voa
  const calmo = window.matchMedia("(prefers-reduced-motion: reduce)");

  const $ = (q, r = document) => r.querySelector(q), $$ = (q, r = document) => [...r.querySelectorAll(q)];
  const entre = (a, b, t) => a + (b - a) * t, prender = x => Math.min(1, Math.max(0, x));
  const passar = t => t < .5 ? 4 * t ** 3 : 1 - (2 - 2 * t) ** 3 / 2;        // acelera e trava, como um carro
  const rgb = c => c[0] === "#" ? [1, 3, 5].map(i => parseInt(c.substr(i, 2), 16)) : c.match(/[\d.]+/g).slice(0, 3).map(Number);
  const misturar = (a, b, t) => { const p = rgb(a), q = rgb(b); return `rgb(${p.map((v, i) => Math.round(entre(v, q[i], t))).join()})`; };

  /* Posição de v numa lista crescente, com casas decimais; e o contrário, o valor numa posição dessas. */
  function lugar(lista, v) {
    let a = 0, b = lista.length - 1;
    if (v <= lista[a]) return a;
    if (v >= lista[b]) return b;
    while (b - a > 1) { const m = (a + b) >> 1; if (lista[m] <= v) a = m; else b = m; }
    return a + (v - lista[a]) / (lista[b] - lista[a]);
  }
  const ler = (lista, i) => { const a = Math.floor(i); return a + 1 < lista.length ? entre(lista[a], lista[a + 1], i - a) : lista[a]; };


  // ---------- circuito ----------

  let cena = null, sel = null, svg = null, traco = "", desvio = 0;

  const indice = s => ((s / cena.total) % 1 + 1) % 1 * (cena.s.length - 1);
  const naPista = s => { const i = indice(s); return [ler(cena.x, i), ler(cena.y, i)]; };

  function desenharCircuito(c) {
    const d = "M" + c.x.map((x, i) => x + " " + c.y[i]).join("L") + "Z", outro = d !== traco;
    cena = c;
    if (outro) {
      traco = d;
      const [x, y] = naPista(0), [xa, ya] = naPista(-15), [xb, yb] = naPista(15), rumo = Math.atan2(yb - ya, xb - xa) * 180 / Math.PI;
      const xadrez = [0, 1, 2, 3, 4, 5].flatMap(i => [0, 1].map(j => `<rect x="${3 * j - 3}" y="${3 * i - 9}" width="3" height="3" fill="${(i + j) % 2 ? "#1F1F1D" : "#fff"}"/>`)).join("");
      const lado = c.y[0] > c.alt / 2 ? 1 : -1;     // a seta do sentido da volta fica do lado de fora da pista
      const fora = Math.cos(rumo * Math.PI / 180) * lado > 0 ? 15 : -15;
      $("#circuito").innerHTML = `<svg viewBox="0 0 ${c.larg} ${c.alt}" aria-hidden="true">
        <path class="via" d="${d}" pathLength="${c.total}"/><path class="troco" d="${d}" pathLength="${c.total}"/>
        <g transform="translate(${x} ${y}) rotate(${rumo})">${xadrez}<path d="M-9 ${fora}H11M6 ${fora - 4}L11 ${fora}L6 ${fora + 4}" stroke="#fff" stroke-width="2"/></g>
        ${c.curvas.map(k => `<g data-curva="${k.curva}"><line x1="${k.xa}" y1="${k.ya}" x2="${k.x}" y2="${k.y}"/><g><circle cx="${k.x}" cy="${k.y}" r="12"/><text x="${k.x}" y="${k.y + .5}">${k.numero}</text></g></g>`).join("")}
        <circle class="ponteiro" r="6"/><g class="carro ref"><circle r="6"/></g><g class="carro comp"><rect x="-5.5" y="-5.5" width="11" height="11"/></g></svg>`;
      $("#circuito").style.aspectRatio = `${c.larg} / ${c.alt}`;
      svg = $("#circuito svg");
    }
    for (const k of c.curvas) $(`g[data-curva="${k.curva}"]`, svg).setAttribute("class", "anel " + k.estado);
    return outro;
  }

  /* Destaca a curva escolhida no circuito, nas barras e nos cartões. O troço branco vai pelo caminho mais curto. */
  function marcar(k) {
    if (k == null) return;
    sel = k;
    for (const e of $$(".anel, .linha, .cartao")) e.toggleAttribute("data-sel", +e.dataset.curva === k);
    for (const e of $$(".linha")) e.setAttribute("aria-pressed", +e.dataset.curva === k);
    const c = cena && cena.curvas.find(c => c.curva === k), linha = $(`.linha[data-curva="${k}"]`), faixa = $(".linhas .faixa");
    if (c && svg) {
      const alvo = -c.ini, troco = $(".troco", svg);
      desvio = alvo + cena.total * Math.round((desvio - alvo) / cena.total);
      troco.style.strokeDasharray = `${c.fim - c.ini} ${cena.total - c.fim + c.ini}`;
      troco.style.strokeDashoffset = desvio;
    }
    if (linha && faixa) faixa.style.setProperty("--lugar", linha.style.getPropertyValue("--lugar"));
    emoldurar();
  }

  function emoldurar() {
    const m = $(".moldura"), c = $(".cartao[data-sel]");
    if (!m) return;
    if (c && c.closest("details")) c.closest("details").open = true;
    m.toggleAttribute("data-ver", !!c);
    if (!c) return;
    const r = c.getBoundingClientRect(), base = m.parentElement.getBoundingClientRect();
    m.style.setProperty("--y", `${r.top - base.top - 7}px`);
    m.style.setProperty("--h", `${r.height + 14}px`);
  }


  // ---------- os dois carros ----------

  let volta = null;                                 // a volta que está a ser animada

  function porCarro(el, s, lado) {
    const [x, y] = naPista(s), [xa, ya] = naPista(s - 8), [xb, yb] = naPista(s + 8), h = Math.hypot(xb - xa, yb - ya) || 1;
    el.setAttribute("transform", `translate(${x - (yb - ya) / h * lado} ${y + (xb - xa) / h * lado}) rotate(${Math.atan2(yb - ya, xb - xa) * 180 / Math.PI})`);
  }

  function pararVolta() {
    const v = volta;
    volta = null;
    if (svg) for (const c of $$(".carro", svg)) c.classList.remove("anda");
    if (v && v.limpar) v.limpar();
  }

  /* Os dois saem juntos de `de` e andam ao ritmo que tiveram na realidade, só que mais depressa: a volta dura `dur` ms. */
  function andar({ de = 0, ate = cena.total, dur, ciclo = false, passo, limpar }) {
    pararVolta();
    const esta = volta = { limpar }, carros = $$(".carro", svg), n = cena.s.length - 1, i0 = de / cena.total * n, i1 = ate / cena.total * n;
    const ref = cena.t, folga = ler(cena.dif, i0), comp = ref.map((t, i) => t + cena.dif[i] - folga);
    const t0 = ler(ref, i0), t1 = Math.max(ler(ref, i1), ler(comp, i1)), inicio = performance.now();
    const onde = (tempos, t) => Math.min(ate, Math.max(de, lugar(tempos, t) / n * cena.total));
    carros.forEach(c => c.classList.add("anda"));
    (function quadro() {
      if (volta !== esta) return;
      const u = (performance.now() - inicio) / dur, t = entre(t0, t1, ciclo ? u % 1 : Math.min(u, 1)), sr = onde(ref, t), sc = onde(comp, t);
      porCarro(carros[0], sr, -4);
      porCarro(carros[1], sc, 4);
      if (passo) passo(sr, sc);
      if (u >= 1 && !ciclo) pararVolta(); else requestAnimationFrame(quadro);
    })();
  }

  /* Ao abrir uma sessão, os carros dão uma volta que desenha a pista; cada curva e a sua barra aparecem quando eles passam. */
  function voltaDeApresentacao() {
    if (calmo.matches) return;
    const via = $(".via", svg), troco = $(".troco", svg), apex = Object.fromEntries(cena.curvas.map(c => [c.curva, c.apex]));
    const espera = () => $$(".anel, .linha");
    espera().forEach(e => e.toggleAttribute("data-espera", true));
    troco.style.opacity = 0;
    const passo = s => {
      via.style.strokeDasharray = `${s} ${cena.total}`;
      for (const e of $$(".anel[data-espera], .linha[data-espera]")) if (apex[e.dataset.curva] <= s) e.removeAttribute("data-espera");
    };
    andar({ dur: 2300, passo, limpar() {
      via.style.strokeDasharray = troco.style.opacity = "";
      espera().forEach(e => e.removeAttribute("data-espera"));
    } });
  }


  // ---------- voos: a linha sai da pista e pousa no desenho da curva ----------

  const ceu = document.createElement("canvas"), pincel = ceu.getContext("2d");
  let noAr = [], cursores = null, aPintar = false;
  ceu.id = "voo";
  ceu.hidden = true;

  /* Dobra a linha P até ser a linha Q. Interpola a direção e o comprimento de cada troço, e não os pontos: a linha
     desenrola-se como um arame, em vez de encolher a meio do caminho. onda: quanto se atrasa o fim em relação ao início.
     Os troços que já chegaram ficam pousados no seu lugar, e é o resto da linha que se acaba de desdobrar a partir deles. */
  function dobra(P, Q, onda) {
    const n = P.length / 2 - 1, saida = new Float32Array(P.length), VOLTA = 2 * Math.PI;
    const medir = L => {
      const comp = new Float32Array(n), dir = new Float32Array(n);
      let ultima = 0;
      for (let i = 0; i < n; i++) {
        const dx = L[2 * i + 2] - L[2 * i], dy = L[2 * i + 3] - L[2 * i + 1], a = dx || dy ? Math.atan2(dy, dx) : ultima;
        comp[i] = Math.hypot(dx, dy);
        ultima = dir[i] = a - VOLTA * Math.round((a - ultima) / VOLTA);      // direções seguidas, sem saltos de uma volta inteira
      }
      return { comp, dir };
    };
    const p = medir(P), q = medir(Q), giro = VOLTA * Math.round(q.dir.reduce((s, a, i) => s + a - p.dir[i], 0) / n / VOLTA);
    return t => {
      let x = 0, y = 0, dx = 0, dy = 0, soma = 0;
      for (let i = 0; i <= n; i++) {
        const e = passar(prender(t * (1 + onda) - onda * i / n)), peso = .08 + e * e;
        saida[2 * i] = x; saida[2 * i + 1] = y;
        dx += peso * (entre(P[2 * i], Q[2 * i], e) - x); dy += peso * (entre(P[2 * i + 1], Q[2 * i + 1], e) - y); soma += peso;
        if (i === n) break;
        const c = entre(p.comp[i], q.comp[i], e), a = entre(p.dir[i], q.dir[i] - giro, e);
        x += c * Math.cos(a); y += c * Math.sin(a);
      }
      for (let i = 0; i < saida.length; i += 2) { saida[i] += dx / soma; saida[i + 1] += dy / soma; }
      return saida;
    };
  }

  function pintarLinha(v, t) {
    const L = v.atual = v.forma(t), e = passar(t);
    pincel.globalAlpha = 1;
    pincel.strokeStyle = misturar(v.cor[0], v.cor[1], e);
    pincel.lineWidth = entre(v.larg[0], v.larg[1], e);
    pincel.lineJoin = "round";
    pincel.beginPath();
    pincel.moveTo(L[0], L[1]);
    for (let i = 2; i < L.length; i += 2) pincel.lineTo(L[i], L[i + 1]);
    pincel.stroke();
  }

  function pintarPontos(v, t) {
    pincel.lineWidth = 1;
    pincel.strokeStyle = "#fff";
    for (const p of v.pontos) {
      const e = passar(t), arco = Math.sin(Math.PI * e) * .12;
      marca(entre(p.x0, p.x1, e) + (p.y1 - p.y0) * arco, entre(p.y0, p.y1, e) - (p.x1 - p.x0) * arco, p);
    }
  }

  function marca(x, y, { cor, r, quadrado }) {
    pincel.globalAlpha = 1;
    pincel.fillStyle = cor;
    pincel.beginPath();
    if (quadrado) pincel.rect(x - r, y - r, 2 * r, 2 * r); else pincel.arc(x, y, r, 0, 7);
    pincel.fill();
    pincel.stroke();
  }

  /* O traço verdadeiro (el) fica escondido até a linha aterrar exatamente em cima dele. */
  function voar(v) {
    v.inicio = performance.now() + (v.espera || 0);
    if (v.de) { v.forma = dobra(v.de, v.para, v.onda || 0); v.atual = v.de; }
    if (v.el) v.el.style.visibility = "hidden";
    noAr.push(v);
    if (!aPintar) { aPintar = true; ceu.hidden = false; requestAnimationFrame(pintar); }
  }
  const aterrar = v => { if (v.el) v.el.style.visibility = ""; };
  function terminarVoos() { noAr.forEach(aterrar); noAr = []; }

  function pintar() {
    const agora = performance.now(), dpr = Math.min(window.devicePixelRatio || 1, 2), w = window.innerWidth, h = window.innerHeight;
    if (ceu.width !== Math.round(w * dpr) || ceu.height !== Math.round(h * dpr)) { ceu.width = Math.round(w * dpr); ceu.height = Math.round(h * dpr); }
    pincel.setTransform(dpr, 0, 0, dpr, 0, 0);
    pincel.globalAlpha = 1;
    pincel.clearRect(0, 0, w, h);
    if (!noAr.length && !cursores) { ceu.hidden = true; aPintar = false; return; }
    noAr = noAr.filter(v => {
      const t = prender((agora - v.inicio) / v.dur);
      if (v.pontos) pintarPontos(v, t); else pintarLinha(v, t);
      if (t < 1) return true;
      aterrar(v);
      return false;
    });
    if (cursores) cursores();
    requestAnimationFrame(pintar);
  }


  // ---------- onde estão as linhas e os pontos de cada vista ----------

  const eixo = (gd, id) => gd._fullLayout[id[0] + "axis" + id.slice(1)];
  const graficos = raiz => $$(".js-plotly-plot", raiz).filter(gd => gd._fullLayout && gd._fullData);
  const escala = () => svg.getScreenCTM();

  /* O troço da pista entre s0 e s1, no circuito do palco. */
  function naPistaDoPalco(s0, s1) {
    const m = escala(), L = new Float32Array(2 * N + 2);
    for (let i = 0; i <= N; i++) { const [x, y] = naPista(entre(s0, s1, i / N)); L[2 * i] = m.a * x + m.e; L[2 * i + 1] = m.d * y + m.f; }
    return L;
  }

  /* As linhas de um gráfico que correspondem a um troço de pista (as que têm meta em vistas.py), metro a metro. */
  function linhasDoGrafico(gd) {
    const r = gd.getBoundingClientRect(), saida = [];
    for (const tr of gd._fullData) {
      if (!/^(delta|atraso|vel-ref|vel-comp|pista)$/.test(tr.meta)) continue;
      const el = $(".trace" + tr.uid, gd), xa = eixo(gd, tr.xaxis), ya = eixo(gd, tr.yaxis), ss = tr.meta === "pista" ? tr.customdata : tr.x, n = ss.length - 1;
      if (!el) continue;
      const s0 = tr.meta === "pista" ? ss[0] : Math.max(ss[0], xa.range[0]), s1 = tr.meta === "pista" ? ss[n] : Math.min(ss[n], xa.range[1]);
      const pts = new Float32Array(2 * N + 2);
      for (let i = 0; i <= N; i++) {
        const j = lugar(ss, entre(s0, s1, i / N));
        pts[2 * i] = r.left + xa._offset + xa.d2p(ler(tr.x, j));
        pts[2 * i + 1] = r.top + ya._offset + ya.d2p(ler(tr.y, j));
      }
      saida.push({ nome: tr.meta, gd, s0, s1, pts, el, cor: tr.line.color, larg: tr.line.width });
    }
    return saida;
  }

  function linhasDosRecortes(raiz) {
    return $$(".recorte", raiz).filter(cx => cx.troco).map(cx => {
      const m = $("svg", cx).getScreenCTM(), pts = cx.troco.pts.map((v, i) => i % 2 ? m.d * v + m.f : m.a * v + m.e);
      return { nome: "recorte", curva: +cx.closest(".cartao").dataset.curva, s0: cx.troco.ini, s1: cx.troco.fim, pts, el: $("svg", cx), cor: COR.laranja, larg: 9 * m.a };
    });
  }
  const linhasDe = raiz => [...graficos(raiz).flatMap(linhasDoGrafico), ...linhasDosRecortes(raiz)];
  const voa = l => l.nome === "pista" || l.nome === "recorte";      // as linhas dos gráficos ficam quietas: só voam os desenhos da curva

  /* Os pontos de um gráfico. ordem: a posição de cada um entre os da mesma curva, que é a ordem das voltas. */
  function pontosDoGrafico(gd) {
    const r = gd.getBoundingClientRect(), saida = [];
    for (const tr of gd._fullData) {
      if (!/^(voltas|trava_m|v_min_kmh|a_fundo_m)-/.test(tr.meta)) continue;
      const el = $(`.trace${tr.uid} .points`, gd), xa = eixo(gd, tr.xaxis), ya = eixo(gd, tr.yaxis), conta = {}, m = tr.marker;
      if (!el) continue;
      const cada = (v, i) => Array.isArray(v) || ArrayBuffer.isView(v) ? v[i] : v, pontos = [];
      for (let i = 0; i < tr.x.length; i++) {
        const x = xa.d2p(tr.x[i]), y = ya.d2p(tr.y[i]), curva = +tr.customdata[i];
        if (!Number.isFinite(x) || !Number.isFinite(y)) continue;
        conta[curva] = (conta[curva] ?? -1) + 1;
        pontos.push({ curva, ordem: conta[curva], x: r.left + xa._offset + x, y: r.top + ya._offset + y, cor: cada(m.color, i), r: cada(m.size, i) / 2, quadrado: cada(m.symbol, i) === "square" });
      }
      saida.push({ nome: tr.meta, el, pontos });
    }
    return saida;
  }

  const faixasDoGrafico = gd => (gd._fullLayout.shapes || []).map((f, i) => ({ nome: f.name && f.name + (f.yref || ""), el: f.name && $(`.shapelayer path[data-index="${i}"]`, gd) }))
    .filter(f => f.el).map(f => ({ ...f, r: f.el.getBoundingClientRect() }));

  const cartoesDe = raiz => Object.fromEntries($$(".cartao", raiz).map(c => [c.dataset.curva, { r: c.getBoundingClientRect() }]));

  /* Desenha em cada cartão o troço de pista da curva, com a fase do cartão a laranja. */
  function desenharRecortes(raiz) {
    if (!cena || !raiz) return;
    for (const cx of $$(".recorte", raiz)) {
      const [ini, fim, de, ate] = ["ini", "fim", "de", "ate"].map(k => +cx.dataset[k]), W = cx.clientWidth || 206, H = cx.clientHeight || 110, folga = 17;
      const chave = [ini, fim, de, ate, W, H, traco.length].join();
      if (cx.troco && cx.troco.chave === chave) continue;
      const pontos = (a, b) => Array.from({ length: N + 1 }, (_, i) => naPista(entre(a, b, i / N))), toda = pontos(ini, fim);
      const xs = toda.map(p => p[0]), ys = toda.map(p => p[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
      const k = Math.min((W - 2 * folga) / Math.max(x1 - x0, 1), (H - 2 * folga) / Math.max(y1 - y0, 1));
      const no = ([x, y]) => [W / 2 + (x - (x0 + x1) / 2) * k, H / 2 + (y - (y0 + y1) / 2) * k];
      const caminho = ps => "M" + ps.map(p => no(p).map(v => v.toFixed(1)).join(" ")).join("L");
      const [xf, yf] = no(toda[N]), [xg, yg] = no(toda[N - 6]), rumo = Math.atan2(yf - yg, xf - xg) * 180 / Math.PI;
      cx.innerHTML = `<svg viewBox="0 0 ${W} ${H}" aria-hidden="true"><path class="estrada" d="${caminho(toda)}"/><path class="fase" d="${caminho(pontos(de, ate))}"/>
        <path class="seta" d="M-1 -9L11 0L-1 9Z" transform="translate(${xf} ${yf}) rotate(${rumo})" style="stroke:none"/>
        <g class="carro ref"><circle r="6"/></g><g class="carro comp"><rect x="-5.5" y="-5.5" width="11" height="11"/></g></svg>`;
      cx.troco = { chave, ini, fim, no, pts: Float32Array.from(toda.flatMap(no)) };
    }
  }


  // ---------- mudar de vista ----------

  let antes = null, atual = null;                   // como estava o ecrã quando se pediu a mudança; a vista que se está a ver

  const palcoVisivel = () => { const r = svg && svg.getBoundingClientRect(); return !!r && r.width > 0 && r.bottom > 40 && r.top < window.innerHeight - 40; };
  const SAIR = "cubic-bezier(.23, 1, .32, 1)", PASSAR = "cubic-bezier(.77, 0, .175, 1)";

  /* Pediu-se outra vista ou outra curva: guarda-se onde estava tudo e, se a próxima vista é o guia, a linha sai da pista. */
  function partir(vista) {
    const raiz = $("#conteudo > .vista");
    if (!raiz || !cena) return;
    largar();
    const voando = new Map(noAr.filter(v => v.el && v.atual).map(v => [v.el, v.atual.slice()]));
    antes = { vista: raiz.dataset.vista, quando: performance.now(), linhas: linhasDe(raiz), cartoes: cartoesDe(raiz) };
    for (const l of antes.linhas) if (voando.has(l.el)) l.pts = voando.get(l.el);
    terminarVoos();
    for (const gd of graficos(raiz)) gd.antes = { dados: gd.data, quando: antes.quando, linhas: linhasDoGrafico(gd).map(l => antes.linhas.find(a => a.el === l.el) || l), pontos: pontosDoGrafico(gd), faixas: faixasDoGrafico(gd) };
    if (vista === antes.vista) return;
    pararVolta();
    raiz.classList.add("sai");
    if (antes.vista === "prioridades") mexerFolha((antes.cartoes[sel] || {}).r, true);
    if (!calmo.matches && palcoVisivel()) levantar(vista);
  }

  /* A folha branca abre-se a partir do cartão escolhido e fecha-se nele: só sai quando o cartão já está pintado por cima. */
  function mexerFolha(cartao, abrir) {
    const f = $("#folha"), m = $(".mesa").getBoundingClientRect();
    f.getAnimations().forEach(a => a.cancel());
    f.style.opacity = abrir ? 1 : "";
    if (!cartao || calmo.matches) return;
    const pequena = { opacity: 1, transform: `translate(${cartao.left - m.left}px, ${cartao.top - m.top}px) scale(${cartao.width / m.width}, ${cartao.height / m.height})` }, inteira = { opacity: 1, transform: "none" };
    f.animate(abrir ? [pequena, inteira] : [{ ...inteira, easing: PASSAR }, { ...pequena, offset: .6 }, pequena], abrir ? { duration: 420, easing: SAIR } : 620);
  }

  /* Logo no clique, a linha sai da pista (ou do recorte do cartão) e cresce sobre a folha, onde espera pelo gráfico. É um
     elemento animado só com transform: continua a andar enquanto o browser está ocupado a desenhar o gráfico. */
  const fio = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  let levantada = null;
  fio.id = "fio";

  function levantar(vista) {
    const c = cena.curvas.find(c => c.curva === sel), recorte = antes.linhas.find(l => l.nome === "recorte" && l.curva === sel);
    pousar();
    if (!c || vista !== "guia") return;
    const P = recorte ? recorte.pts : naPistaDoPalco(...c.janela), xs = P.filter((_, i) => i % 2 === 0), ys = P.filter((_, i) => i % 2);
    const m = $(".mesa").getBoundingClientRect(), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    const alto = Math.max(m.top, 0), baixo = Math.min(m.bottom, window.innerHeight), k = Math.min(.6 * m.width / (x1 - x0), .6 * (baixo - alto) / (y1 - y0), 7);
    const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, fx = (m.left + m.right) / 2, fy = (alto + baixo) / 2;
    levantada = P.map((v, i) => i % 2 ? fy + (v - cy) * k : fx + (v - cx) * k);
    fio.innerHTML = `<path d="M${Array.from({ length: N + 1 }, (_, i) => levantada[2 * i].toFixed(1) + " " + levantada[2 * i + 1].toFixed(1)).join("L")}"/>`;
    document.body.append(fio);
    fio.animate([{ transform: `translate(${cx - fx / k}px, ${cy - fy / k}px) scale(${1 / k})` }, { transform: "none" }], { duration: 900, easing: "cubic-bezier(.16, 1, .3, 1)" });
  }
  function pousar() { fio.remove(); levantada = null; }

  function graficosProntos(raiz) {
    return new Promise(pronto => {
      const inicio = performance.now();
      (function ver() {
        const todos = $$(".dash-graph", raiz).every(g => { const gd = $(".js-plotly-plot", g); return gd && gd._fullData && $(".main-svg", gd); });
        // só no quadro seguinte é que o relógio das animações volta a estar certo, depois de o Plotly ter prendido o browser
        requestAnimationFrame(todos || performance.now() - inicio > 2500 ? pronto : ver);
      })();
    });
  }

  /* Chegou o conteúdo novo. Fica escondido até os gráficos estarem desenhados, e então a linha pousa. */
  function chegar(raiz, nova) {
    const a = antes;
    antes = null;
    desenharRecortes(raiz);
    marcar(sel);
    if (!nova) { arrumarCartoes(raiz, a); return; }              // mesma vista: cada gráfico trata de si, em redesenhado()
    const mostrar = () => { raiz.classList.remove("escondida"); raiz.classList.add("entra"); }, seguro = setTimeout(mostrar, 3000);
    raiz.classList.add("escondida");
    graficosProntos(raiz).then(() => {
      clearTimeout(seguro);
      mostrar();
      if (!raiz.isConnected) return;
      graficos(raiz).forEach(ligarGrafico);
      emoldurar();
      if (raiz.dataset.vista !== "prioridades") $("#folha").style.opacity = "";
      else if (a) mexerFolha(($(".cartao[data-sel]", raiz) || raiz).getBoundingClientRect(), false);
      if (a && !calmo.matches && palcoVisivel()) descolar(raiz); else pousar();      // ao abrir a app não há voos: o que se segue é a volta dos carros
    });
  }

  /* No traçado do guia, os pontos e os nomes esperam que a pista pouse, porque a linha que voa passa por cima deles. */
  function marcasDepois(l, dur) {
    if (l.nome !== "pista") return;
    for (const e of $$(".trace, .annotation", l.gd)) if (e !== l.el) e.animate([{ opacity: 0 }, { opacity: 0, offset: .8 }, { opacity: 1 }], dur * 1.25);
  }

  function descolar(raiz) {
    const m = levantada && new DOMMatrix(getComputedStyle(fio).transform), suspensa = m && levantada.map((v, i) => v * m.a + (i % 2 ? m.f : m.e));
    linhasDe(raiz).filter(voa).forEach((l, i) => {
      voar({ de: suspensa || naPistaDoPalco(l.s0, l.s1), para: l.pts, cor: [COR.laranja, l.cor], larg: [suspensa ? 10 * m.a : VIA * escala().a, l.larg], el: l.el,
        dur: 600, espera: l.nome === "recorte" ? 90 + i * 80 : 0, onda: .25 });
      marcasDepois(l, 600);
    });
    requestAnimationFrame(() => requestAnimationFrame(pousar));      // a partir daqui a linha é a do voo
  }

  /* A mesma vista com outra curva, outros pilotos ou outros filtros: o que lá estava transforma-se no que lá fica. */
  function redesenhado(gd) {
    const a = gd.antes;
    if (!a || a.dados === gd.data) return;
    gd.antes = null;
    if (calmo.matches || performance.now() - a.quando > 8000) return;
    for (const l of linhasDoGrafico(gd).filter(voa)) {
      const v = a.linhas.find(x => x.nome === l.nome);
      if (!v || !v.pts.some((x, i) => Math.abs(x - l.pts[i]) > .5)) continue;
      voar({ de: v.pts, para: l.pts, cor: [v.cor, l.cor], larg: [v.larg, l.larg], el: l.el, dur: 460 });
      marcasDepois(l, 460);
    }
    for (const g of pontosDoGrafico(gd)) {
      const v = a.pontos.find(x => x.nome === g.nome), de = v && new Map(v.pontos.map(p => [p.curva + ":" + p.ordem, p]));
      if (!v) continue;
      const pontos = g.pontos.map(p => { const o = de.get(p.curva + ":" + p.ordem) || p; return { ...p, x0: o.x, y0: o.y, x1: p.x, y1: p.y }; });
      if (pontos.some(p => Math.abs(p.x0 - p.x1) + Math.abs(p.y0 - p.y1) > 1)) voar({ pontos, el: g.el, dur: 460 });
    }
    for (const f of faixasDoGrafico(gd)) {
      const v = a.faixas.find(x => x.nome === f.nome);
      if (!v || !f.r.width || !f.r.height || Math.abs(v.r.left - f.r.left) + Math.abs(v.r.top - f.r.top) + Math.abs(v.r.width - f.r.width) < 1) continue;
      f.el.style.transformBox = "fill-box";
      f.el.style.transformOrigin = "0 0";
      f.el.animate([{ transform: `translate(${v.r.left - f.r.left}px, ${v.r.top - f.r.top}px) scale(${v.r.width / f.r.width}, ${v.r.height / f.r.height})` }, { transform: "none" }],
        { duration: 360, easing: PASSAR });
    }
  }

  function ligarGrafico(gd) {
    if (gd.ligado || !gd.on) return;
    gd.ligado = true;
    gd.on("plotly_afterplot", () => redesenhado(gd));
    if (!/"(delta|canais)"/.test(gd.parentElement.id)) return;
    gd.addEventListener("pointermove", e => seguir(gd, e));
    gd.addEventListener("pointerleave", largar);
  }

  // ---------- cursor dos gráficos: segue o rato, e lê as linhas também entre as amostras ----------

  const mira = document.createElement("div"), leitura = document.createElement("div");
  mira.id = "mira";
  leitura.id = "leitura";
  const decimais = (v, n) => (v < 0 ? "−" : "") + Math.abs(v).toFixed(n).replace(".", ","), segundos = v => (v < 0 ? "" : "+") + decimais(v, 3) + " s";
  const CANAIS = [["vel", "Velocidade (km/h)", v => decimais(v, 0)], ["acel", "Acelerador (%)", v => decimais(v, 0)], ["mud", "Mudança", v => v + "ª"], ["trav", "Travão", v => v ? "sim" : "não"]];
  let lido = null;                                  // dados do gráfico para que a caixa está montada

  function montarLeitura(gd, linhas) {
    lido = gd.data;
    const delta = linhas.delta, nome = k => linhas[k].name.split(",")[0];
    leitura.className = delta ? "" : "canais";
    leitura.innerHTML = delta ? `<span data-v="onde"></span><strong data-v="valor"></strong><span data-v="margem"></span>`
      : `<span data-v="onde"></span><table><tr><td></td><th class="ref"></th><th class="comp"></th></tr>${CANAIS.map(([c, t]) => `<tr><td>${t}</td><td data-v="${c}-ref"></td><td data-v="${c}-comp"></td></tr>`).join("")}</table><p><span></span><strong data-v="valor"></strong></p>`;
    if (!delta) { $(".ref", leitura).textContent = nome("vel-ref"); $(".comp", leitura).textContent = nome("vel-comp"); $("p span", leitura).textContent = `Atraso de ${nome("vel-comp")}`; }
    mira.innerHTML = "<i></i>" + Object.keys(linhas).filter(k => !k.startsWith("trav")).map(k => `<b data-l="${k}" class="${k.endsWith("ref") ? "ref" : "comp"}"></b>`).join("");
  }

  function seguir(gd, e) {
    if (!gd._fullLayout || !cena) return;
    const linhas = Object.fromEntries(gd._fullData.filter(t => /^(delta|atraso|(vel|acel|mud|trav)-(ref|comp))$/.test(t.meta)).map(t => [t.meta, t]));
    const tempo = linhas.delta || linhas.atraso, r = gd.getBoundingClientRect(), area = gd._fullLayout._size;
    if (!tempo) return;
    const xa = eixo(gd, tempo.xaxis), px = e.clientX - r.left - xa._offset, py = e.clientY - r.top - area.t;
    if (px < 0 || px > xa._length || py < 0 || py > area.h) { largar(); return; }
    if (lido !== gd.data) montarLeitura(gd, linhas);
    const s = xa.p2d(px), topo = r.top + area.t, por = (k, v) => { const el = $(`[data-v="${k}"]`, leitura); if (el && el.textContent !== v) el.textContent = v; };
    $("i", mira).style.cssText = `height: ${area.h}px; transform: translate(${e.clientX}px, ${topo}px)`;
    for (const [k, t] of Object.entries(linhas)) {
      const j = lugar(t.x, s), degrau = /^(mud|trav)/.test(k), v = degrau ? t.y[Math.floor(j)] : ler(t.y, j), canal = CANAIS.find(c => k.startsWith(c[0] + "-"));
      if (canal) por(k, canal[2](v));
      const pino = $(`[data-l="${k}"]`, mira), ya = eixo(gd, t.yaxis);
      if (pino) pino.style.transform = `translate(${e.clientX}px, ${r.top + ya._offset + ya.d2p(v)}px)`;
      if (t === tempo) { por("valor", segundos(v)); por("margem", (t.hovertext || [])[Math.round(j)] || ""); }
    }
    const curva = linhas.delta && cena.curvas.find(c => s >= c.ini && s < c.fim);
    por("onde", (curva ? curva.titulo + ", " : "") + decimais(s, 0) + " m" + (curva ? "" : " da volta"));
    // nos canais, a caixa fica ao lado dos gráficos, para não os tapar; onde não couber, e no panorama, acompanha a linha
    const larg = linhas.delta ? 200 : 236, alto = linhas.delta ? 88 : 178, cabe = x => x + larg <= window.innerWidth - 8, fora = r.right + 8;
    const x = !linhas.delta && cabe(fora) ? fora : cabe(e.clientX + 18) ? e.clientX + 18 : e.clientX - 18 - larg;
    leitura.style.transform = `translate(${x}px, ${Math.max(8, Math.min(e.clientY - alto / 2, window.innerHeight - alto - 8))}px)`;
    mira.toggleAttribute("data-ver", true);
    leitura.toggleAttribute("data-ver", true);
    apontar(s);                                     // e no circuito vê-se em que sítio da pista se está
  }

  function largar() {
    mira.removeAttribute("data-ver");
    leitura.removeAttribute("data-ver");
    apontar(null);
  }

  function apontar(s) {
    const p = svg && $(".ponteiro", svg);
    if (!p) return;
    p.classList.toggle("anda", s != null);
    if (s != null) { const [x, y] = naPista(s); p.setAttribute("cx", x); p.setAttribute("cy", y); }
  }

  /* Cartões que mudam de lugar deslizam até lá; os novos pintam-se. */
  function arrumarCartoes(raiz, a) {
    if (!a || calmo.matches) return;
    const novos = $$(".cartao", raiz).filter(c => {
      const v = a.cartoes[c.dataset.curva], r = c.getBoundingClientRect();
      if (v && Math.abs(v.r.top - r.top) > 1) c.animate([{ transform: `translateY(${v.r.top - r.top}px)` }, { transform: "none" }], { duration: 460, easing: PASSAR });
      return !v;
    });
    novos.forEach((c, i) => c.animate([{ clipPath: "inset(0 100% 0 0)" }, { clipPath: "inset(0)" }], { duration: 420, delay: i * 60, fill: "backwards", easing: PASSAR }));
    if (!palcoVisivel()) return;
    linhasDosRecortes(raiz).filter(l => !a.cartoes[l.curva]).forEach((l, i) =>
      voar({ de: naPistaDoPalco(l.s0, l.s1), para: l.pts, cor: [COR.laranja, l.cor], larg: [VIA * escala().a, l.larg], el: l.el, dur: 600, espera: 90 + i * 80, onda: .25 }));
  }


  // ---------- repetir a volta (complemento opcional do m2, 5.4) ----------

  /* No detalhe e no guia repete-se só a curva, em tempo real; nas outras vistas, a volta inteira em cerca de 10 s.
     Os dois carros andam na pista e, ao mesmo tempo, nas linhas da vista. */
  function repetir() {
    const botao = $("#repetir");
    if (botao.hasAttribute("data-anda")) { pararVolta(); return; }
    if (!cena || !svg) return;
    terminarVoos();
    const raiz = $("#conteudo > .vista"), linhas = raiz ? linhasDe(raiz).filter(l => l.nome !== "recorte" || l.curva === sel) : [];
    const curva = linhas.find(l => l.nome === "vel-ref" || l.nome === "pista"), de = curva ? curva.s0 : 0, ate = curva ? curva.s1 : cena.total, folga = ler(cena.dif, de / cena.total * (cena.s.length - 1));
    const ponto = (l, s) => { const i = 2 * Math.round(prender((s - l.s0) / (l.s1 - l.s0)) * N); return [l.pts[i], l.pts[i + 1]]; };
    const carro = (l, s, comp) => { if (s < l.s0 || s > l.s1) return; pincel.lineWidth = 2; pincel.strokeStyle = "#fff"; marca(...ponto(l, s), { cor: comp ? COR.laranja : COR.azul, r: comp ? 6 : 8, quadrado: comp }); };
    let sr = de, sc = de;
    cursores = () => {
      for (const l of linhas) {
        if (l.nome === "delta" || l.nome === "atraso") { carro(l, sr, true); etiqueta(...ponto(l, sr), ler(cena.dif, indice(Math.min(sr, cena.total - .01))) - folga); } else {
          if (l.nome !== "vel-comp") carro(l, sr, false);
          if (l.nome !== "vel-ref") carro(l, sc, true);
        }
      }
    };
    botao.toggleAttribute("data-anda", true);
    botao.title = "Parar";
    const n = cena.s.length - 1, real = 1000 * (ler(cena.t, ate / cena.total * n) - ler(cena.t, de / cena.total * n));
    andar({ de, ate, dur: curva ? real : real / 8, passo(a, b) { sr = a; sc = b; }, limpar() { cursores = null; botao.removeAttribute("data-anda"); botao.title = "Repetir a volta"; } });
    if (!aPintar) { aPintar = true; ceu.hidden = false; requestAnimationFrame(pintar); }
  }

  function etiqueta(x, y, v) {
    const texto = segundos(v);
    pincel.globalAlpha = 1;
    pincel.font = "700 20px 'Barlow Condensed'";
    const w = pincel.measureText(texto).width + 14, acima = y > 90 ? y - 40 : y + 14;
    pincel.fillStyle = "#1F1F1D";
    pincel.fillRect(x - w / 2, acima, w, 27);
    pincel.fillStyle = "#fff";
    pincel.textAlign = "center";
    pincel.textBaseline = "middle";
    pincel.fillText(texto, x, acima + 14.5);
  }

  /* Com o rato num cartão, os dois carros fazem a curva no recorte. */
  function fazerCurva(cartao) {
    const cx = $(".recorte", cartao), t = cx && cx.troco;
    if (!t || calmo.matches || cartao.fazCurva) return;
    const carros = $$(".carro", cx), n = cena.s.length - 1, i0 = t.ini / cena.total * n, i1 = t.fim / cena.total * n, folga = ler(cena.dif, i0), inicio = performance.now();
    const comp = cena.t.map((v, i) => v + cena.dif[i] - folga), t0 = ler(cena.t, i0), t1 = Math.max(ler(cena.t, i1), ler(comp, i1)), dur = (t1 - t0) * 420;
    const por = (el, tempos, tt, lado) => {
      const s = Math.min(t.fim, Math.max(t.ini, lugar(tempos, tt) / n * cena.total)), [x, y] = t.no(naPista(s)), [xa, ya] = t.no(naPista(s - 4)), [xb, yb] = t.no(naPista(s + 4)), h = Math.hypot(xb - xa, yb - ya) || 1;
      el.setAttribute("transform", `translate(${x - (yb - ya) / h * lado} ${y + (xb - xa) / h * lado}) rotate(${Math.atan2(yb - ya, xb - xa) * 180 / Math.PI})`);
    };
    cartao.fazCurva = true;
    carros.forEach(c => c.classList.add("anda"));
    (function quadro() {
      const u = (performance.now() - inicio) / dur;
      if (u >= 1 || !cartao.matches(":hover") || !cx.isConnected) { cartao.fazCurva = false; carros.forEach(c => c.classList.remove("anda")); return; }
      por(carros[0], cena.t, entre(t0, t1, u), -4);
      por(carros[1], comp, entre(t0, t1, u), 4);
      requestAnimationFrame(quadro);
    })();
  }


  // ---------- topo e separadores ----------

  /* A tinta branca desliza para a opção escolhida: primeiro estica-se até lá, depois larga a que deixou de ser escolhida. */
  function pintarEscolhas() {
    for (const g of $$(".pintado")) {
      const tinta = $(".tinta", g), op = $("label.selected", g);
      if (!op) continue;
      const g0 = g.getBoundingClientRect(), r = op.getBoundingClientRect(), a = new DOMMatrix(getComputedStyle(tinta).transform);
      const de = { x0: a.e, x1: a.e + 100 * a.a, y: a.f }, para = { x0: r.left - g0.left, x1: r.right - g0.left, y: r.top - g0.top };
      const em = (x0, x1) => `translate(${x0}px, ${para.y}px) scale(${(x1 - x0) / 100}, ${r.height / 100})`, fim = em(para.x0, para.x1);
      if (tinta.fim === fim) continue;
      tinta.fim = fim;
      tinta.getAnimations().forEach(x => x.cancel());
      tinta.style.transform = fim;
      if (a.a && de.y === para.y && !calmo.matches) tinta.animate([{ transform: em(de.x0, de.x1), easing: "cubic-bezier(.3, 0, .6, 1)" },
        { transform: em(Math.min(de.x0, para.x0), Math.max(de.x1, para.x1)), offset: .4, easing: SAIR }, { transform: fim }], { duration: 400 });
    }
  }

  /* Peças da placa que mudaram de algarismo viram-se, umas a seguir às outras. */
  function virarPecas(mudancas) {
    if (calmo.matches) return;
    const pecas = new Set(mudancas.map(m => (m.target.nodeType === 3 ? m.target.parentElement : m.target)).filter(e => e && e.classList.contains("peca")));
    for (const m of mudancas) for (const e of m.addedNodes) if (e.nodeType === 1) $$(".peca", e).forEach(p => pecas.add(p));
    [...pecas].forEach((p, i) => p.animate([{ transform: "rotateX(-92deg)" }, { transform: "none" }], { duration: 300, delay: i * 28, fill: "backwards", easing: SAIR }));
  }

  /* Ao trocar os pilotos, os nomes cruzam-se: um ultrapassa o outro. */
  function ultrapassar() {
    const a = $("#ref"), b = $("#comp"), ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect(), dx = rb.left - ra.left, dy = rb.top - ra.top;
    if (calmo.matches) return;
    const op = { duration: 480, easing: PASSAR };
    a.animate([{ transform: `translate(${dx}px, ${dy}px)` }, { transform: `translate(${dx / 2}px, ${dy / 2 - 22}px)` }, { transform: "none" }], op);
    b.animate([{ transform: `translate(${-dx}px, ${-dy}px)` }, { transform: `translate(${-dx / 2}px, ${-dy / 2 + 22}px)` }, { transform: "none" }], op);
  }

  let dica;
  function mostrarDica(el) {
    const c = el && cena && cena.curvas.find(c => c.curva === +el.dataset.curva);
    dica.toggleAttribute("data-ver", !!c);
    if (!c) return;
    dica.replaceChildren(Object.assign(document.createElement("b"), { textContent: c.titulo }), ...c.frases.map(f => Object.assign(document.createElement("span"), { textContent: f })));
    const r = el.getBoundingClientRect(), d = dica.getBoundingClientRect(), largo = window.innerWidth > 1100;
    const x = el.matches(".linha") && largo ? r.right + 10 : r.left + r.width / 2 - d.width / 2, y = el.matches(".linha") && largo ? r.top + r.height / 2 - d.height / 2 : r.top - d.height - 8;
    dica.style.transform = `translate(${Math.max(8, Math.min(x, window.innerWidth - d.width - 8))}px, ${y < 8 ? r.bottom + 8 : Math.min(y, window.innerHeight - d.height - 8)}px)`;
  }


  // ---------- ligação à página ----------

  let ligado = false, relogio = 0, limite = 0;

  function ligar() {
    if (ligado || !$("#conteudo") || !window.Plotly) return;
    ligado = true;
    // o Dash pede ao Plotly para ajustar o tamanho duas vezes a seguir a cada desenho; se o tamanho é o mesmo, não vale a pena desenhar outra vez
    const ajustar = window.Plotly.Plots.resize;
    window.Plotly.Plots.resize = gd => gd && gd._fullLayout && Math.abs(gd._fullLayout.width - gd.clientWidth) < 1 && Math.abs(gd._fullLayout.height - gd.clientHeight) < 1 ? Promise.resolve(gd) : ajustar(gd);
    dica = document.createElement("div");
    dica.id = "dica";
    document.body.append(ceu, dica, mira, leitura);

    const chaves = new MutationObserver(ver);
    function ver() {
      const raiz = $("#conteudo > .vista");
      if (!raiz) { atual = null; return; }
      const nova = !atual || atual.raiz !== raiz;
      if (!nova && atual.chave === raiz.dataset.chave) return;
      atual = { raiz, chave: raiz.dataset.chave };
      if (nova) { chaves.disconnect(); chaves.observe(raiz, { attributes: true, attributeFilter: ["data-chave"] }); }
      chegar(raiz, nova);
    }
    new MutationObserver(ver).observe($("#conteudo"), { childList: true });
    new MutationObserver(() => {
      if (!cena && !calmo.matches) for (const e of $$(".linha")) e.toggleAttribute("data-espera", true);      // ao abrir, esperam pelos carros
      marcar(sel);
    }).observe($("#barras"), { childList: true, subtree: true, attributes: true, attributeFilter: ["style"] });
    new MutationObserver(virarPecas).observe($("#resumo"), { childList: true, subtree: true, characterData: true });
    for (const g of $$(".pintado")) new MutationObserver(pintarEscolhas).observe(g.firstElementChild, { subtree: true, childList: true, attributes: true, attributeFilter: ["class"] });
    ver();
    pintarEscolhas();
    document.fonts.ready.then(() => { pintarEscolhas(); emoldurar(); });

    document.addEventListener("click", e => {
      const el = e.target.closest(".anel, .linha, .cartao");
      if (!el || e.target.closest(".acoes") || +el.dataset.curva === sel) return;
      marcar(+el.dataset.curva);                    // o destaque é logo; os gráficos vêm a seguir
      window.dash_clientside.set_props("curva", { data: sel });
    });
    document.addEventListener("pointerover", e => {
      if (e.pointerType === "touch" || !e.target.closest) return;
      mostrarDica(e.target.closest(".anel, .linha"));
      const c = e.target.closest(".cartao");
      if (c && !c.contains(e.relatedTarget)) fazerCurva(c);
    });
    document.addEventListener("focusin", e => mostrarDica(e.target.matches(".linha:focus-visible") ? e.target : null));
    window.addEventListener("resize", () => { terminarVoos(); pintarEscolhas(); emoldurar(); desenharRecortes($("#conteudo > .vista")); });
    window.addEventListener("scroll", () => { largar(); if (noAr.length || cursores) { terminarVoos(); if (cursores) pararVolta(); } }, { passive: true });
    window.addEventListener("beforeprint", () => { terminarVoos(); pousar(); });
  }

  function acabarEspera() {
    clearTimeout(relogio);
    clearTimeout(limite);
    if (document.body.hasAttribute("data-espera")) pararVolta();
    document.body.removeAttribute("data-espera");
  }

  window.dash_clientside = Object.assign({}, window.dash_clientside, { avi: {
    /* Mudaram os pilotos ou a sessão: se a resposta demorar, os carros andam às voltas até ela chegar. */
    esperar() {
      ligar();
      if (document.body.hasAttribute("data-espera")) return;
      clearTimeout(relogio);
      relogio = setTimeout(() => {
        document.body.toggleAttribute("data-espera", true);
        if (svg && !calmo.matches) andar({ dur: 2600, ciclo: true });
        limite = setTimeout(acabarEspera, 30000);
      }, 280);
    },
    cena(c) {
      ligar();
      if (!c) { if (c === null) acabarEspera(); return; }
      acabarEspera();
      const outro = desenharCircuito(c);
      desenharRecortes($("#conteudo > .vista"));
      marcar(sel);
      if (outro) voltaDeApresentacao();
    },
    partir(vista, curva) {
      ligar();
      if (curva == null) return;
      partir(vista);
      marcar(curva);
    },
    escolher() {
      const nao = window.dash_clientside.no_update, t = window.dash_clientside.callback_context.triggered[0];
      if (!t || !t.value) return [nao, nao];        // elemento acabado de desenhar, ainda sem clique
      const id = JSON.parse(t.prop_id.slice(0, t.prop_id.lastIndexOf(".")));
      if (id.tipo === "cartao") return [id.curva, id.vista];
      const k = [].concat(t.value.points[0].customdata ?? [])[0];
      return [k == null || id.nome === "tracado" ? nao : +k, nao];
    },
    trocar(n, ref, comp) {
      const nao = window.dash_clientside.no_update;
      if (!n || !ref || !comp) return [nao, nao];
      ultrapassar();
      return [comp, ref];
    },
    repetir,
    imprimir() { window.print(); },
  } });
})();
