"""
🐍 Labirinto das Cobrinhas
==========================
Jogo completo em um único arquivo, pronto para o Streamlit Cloud.

Como rodar localmente:
    pip install streamlit pandas
    streamlit run app.py

Controles
---------
Teclado : Setas ou W/A/S/D = mover | C = trocar cor | Enter = reiniciar (cobrinha parada)
Celular : D-pad na tela, botão "Iniciar / Reiniciar", botão "Cor" e gestos de deslizar no tabuleiro.
"""

import json

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

# --------------------------------------------------------------------------- #
# Configuração da página
# --------------------------------------------------------------------------- #
st.set_page_config(
    page_title="Labirinto das Cobrinhas",
    page_icon="🐍",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
      .block-container {padding-top: 1.4rem; padding-bottom: 2rem; max-width: 640px;}
      h1 {text-align: center; margin-bottom: 0;}
      .sub {text-align: center; opacity: .75; margin: 0 0 .6rem 0;}
    </style>
    """,
    unsafe_allow_html=True,
)

# --------------------------------------------------------------------------- #
# Dados do jogo (estruturados com pandas)
# --------------------------------------------------------------------------- #
COLS, ROWS = 20, 20

# '#' = pedra | '.' = caminho livre
MAZE = [
    "....................",
    "....................",
    "...####......####...",
    "...#............#...",
    "...#............#...",
    "....................",
    "......###..###......",
    "....................",
    "....#..........#....",
    ".........##.........",
    ".........##.........",
    "....#..........#....",
    "....................",
    "......###..###......",
    "....................",
    "...#............#...",
    "...#............#...",
    "...####......####...",
    "....................",
    "....................",
]
assert len(MAZE) == ROWS and all(len(r) == COLS for r in MAZE), "Labirinto inválido"

START_POS = {"x": 5, "y": 7}  # casa livre onde a cobrinha nasce
assert MAZE[START_POS["y"]][START_POS["x"]] == "."

# Velocidade: começa devagar e acelera a cada fruta comida
INTERVAL_START_MS = 200
INTERVAL_STEP_MS = 6
INTERVAL_MIN_MS = 70

df_frutas = pd.DataFrame(
    [
        {"nome": "Maçã", "emoji": "🍎", "cor": "#ef4444"},
        {"nome": "Banana", "emoji": "🍌", "cor": "#facc15"},
        {"nome": "Uva", "emoji": "🍇", "cor": "#a855f7"},
        {"nome": "Morango", "emoji": "🍓", "cor": "#f43f5e"},
        {"nome": "Laranja", "emoji": "🍊", "cor": "#fb923c"},
        {"nome": "Melancia", "emoji": "🍉", "cor": "#22c55e"},
        {"nome": "Cereja", "emoji": "🍒", "cor": "#be123c"},
        {"nome": "Abacaxi", "emoji": "🍍", "cor": "#eab308"},
        {"nome": "Pêssego", "emoji": "🍑", "cor": "#fdba74"},
        {"nome": "Kiwi", "emoji": "🥝", "cor": "#84cc16"},
    ]
)

df_cores = pd.DataFrame(
    [
        {"nome": "Verde", "main": "#22c55e", "light": "#bbf7d0"},
        {"nome": "Azul", "main": "#3b82f6", "light": "#bfdbfe"},
        {"nome": "Rosa", "main": "#ec4899", "light": "#fbcfe8"},
        {"nome": "Laranja", "main": "#f97316", "light": "#fed7aa"},
        {"nome": "Roxo", "main": "#a855f7", "light": "#e9d5ff"},
        {"nome": "Ciano", "main": "#06b6d4", "light": "#a5f3fc"},
        {"nome": "Amarelo", "main": "#eab308", "light": "#fef08a"},
    ]
)

df_velocidade = pd.DataFrame({"frutas": range(0, 31)})
df_velocidade["intervalo_ms"] = (INTERVAL_START_MS - INTERVAL_STEP_MS * df_velocidade["frutas"]).clip(
    lower=INTERVAL_MIN_MS
)
df_velocidade["casas_por_segundo"] = (1000 / df_velocidade["intervalo_ms"]).round(2)

df_pedras = pd.DataFrame(
    [(x, y) for y, row in enumerate(MAZE) for x, ch in enumerate(row) if ch == "#"],
    columns=["x", "y"],
)

CONFIG = {
    "cols": COLS,
    "rows": ROWS,
    "maze": MAZE,
    "start": START_POS,
    "frutas": df_frutas.to_dict("records"),
    "cores": df_cores.to_dict("records"),
    "interval_start": INTERVAL_START_MS,
    "interval_step": INTERVAL_STEP_MS,
    "interval_min": INTERVAL_MIN_MS,
}

# --------------------------------------------------------------------------- #
# Jogo em HTML5 + CSS + JS (renderizado em canvas)
# --------------------------------------------------------------------------- #
GAME_HTML = r"""
<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
<style>
  *{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
  html,body{margin:0;padding:0;background:transparent;
    font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;color:#e2e8f0}
  #app{max-width:540px;margin:0 auto;padding:10px;background:#0f172a;border-radius:18px;
    user-select:none;-webkit-user-select:none;touch-action:manipulation}
  .hud{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-bottom:8px}
  .chip{background:#1e293b;border-radius:10px;padding:6px 4px;text-align:center}
  .chip small{display:block;font-size:10px;letter-spacing:.06em;text-transform:uppercase;color:#94a3b8}
  .chip b{font-size:18px;color:#f8fafc}
  #boardwrap{position:relative;margin:0 auto;border-radius:12px;overflow:hidden;
    border:2px solid #334155;touch-action:none;background:#0b1224}
  canvas{display:block;touch-action:none}
  #overlay{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;
    background:rgba(2,6,23,.80);text-align:center;padding:14px}
  #overlay[hidden]{display:none}
  #overlay .box{max-width:92%}
  #overlay h2{margin:0 0 6px;font-size:26px;color:#f8fafc}
  #overlay p{margin:4px 0;color:#cbd5e1;font-size:14px}
  #overlay .big{font-size:20px;margin:8px 0 2px}
  #overlay .big b{color:#facc15}
  #ovEaten{font-size:18px;margin:6px 0 10px;min-height:22px;color:#e2e8f0}
  button{font:inherit;cursor:pointer;border:0;color:#f8fafc;touch-action:manipulation}
  #ovBtn{background:#22c55e;color:#052e16;font-weight:700;font-size:16px;padding:10px 18px;border-radius:12px}
  #ovBtn:active{transform:scale(.97)}
  .controls{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:10px}
  .dpad{display:grid;gap:6px;grid-template-columns:repeat(3,58px);grid-template-rows:repeat(3,58px);
    grid-template-areas:". up ." "left . right" ". down ."}
  .b{background:#1e293b;border-radius:14px;font-size:22px;border:1px solid #334155;
    display:flex;align-items:center;justify-content:center}
  .b:active,.b.on{background:#334155;transform:scale(.95)}
  .up{grid-area:up}.left{grid-area:left}.right{grid-area:right}.down{grid-area:down}
  .side{flex:1;display:flex;flex-direction:column;gap:8px;max-width:220px}
  .act{background:#2563eb;border-radius:14px;padding:14px 10px;font-weight:700;font-size:15px}
  .act:active{transform:scale(.97);filter:brightness(1.15)}
  #btnColor{background:#7c3aed;display:flex;align-items:center;justify-content:center;gap:8px}
  #sw{display:inline-block;width:18px;height:18px;border-radius:50%;border:2px solid #fff}
  .hint{margin-top:8px;text-align:center;font-size:12px;color:#94a3b8}
  .hint kbd{background:#1e293b;border:1px solid #334155;border-radius:5px;padding:1px 5px;color:#e2e8f0}
</style>
</head>
<body>
<div id="app" tabindex="0">
  <div class="hud">
    <div class="chip"><small>Pontos</small><b id="hScore">0</b></div>
    <div class="chip"><small>Recorde</small><b id="hBest">0</b></div>
    <div class="chip"><small>Tamanho</small><b id="hLen">1</b></div>
    <div class="chip"><small>Velocidade</small><b id="hSpd">0</b></div>
  </div>

  <div id="boardwrap">
    <canvas id="c"></canvas>
    <div id="overlay" hidden>
      <div class="box">
        <h2 id="ovTitle">💀 Fim de Jogo</h2>
        <p id="ovReason"></p>
        <div class="big">Placar: <b id="ovScore">0</b></div>
        <p id="ovBest"></p>
        <div id="ovEaten"></div>
        <button id="ovBtn">🔄 Reiniciar (Enter)</button>
      </div>
    </div>
  </div>

  <div class="controls">
    <div class="dpad">
      <button class="b up" data-d="up" aria-label="Cima">▲</button>
      <button class="b left" data-d="left" aria-label="Esquerda">◀</button>
      <button class="b right" data-d="right" aria-label="Direita">▶</button>
      <button class="b down" data-d="down" aria-label="Baixo">▼</button>
    </div>
    <div class="side">
      <button id="btnStart" class="act">🚀 Iniciar / Reiniciar</button>
      <button id="btnColor" class="act">🎨 Cor <span id="sw"></span></button>
    </div>
  </div>
  <div class="hint">⌨️ <kbd>←↑↓→</kbd> ou <kbd>WASD</kbd> mover · <kbd>C</kbd> cor · <kbd>Enter</kbd> reiniciar</div>
</div>

<script>
(function(){
  "use strict";
  const CFG = __CONFIG__;
  const COLS = CFG.cols, ROWS = CFG.rows;
  const BEST_KEY = "labirinto_cobrinhas_best";

  // ---------- Labirinto ----------
  const stones = new Set();
  const stoneList = [];
  CFG.maze.forEach((row, y) => {
    for (let x = 0; x < row.length; x++) {
      if (row[x] === "#") { stones.add(x + "," + y); stoneList.push({x, y}); }
    }
  });

  // ---------- Elementos ----------
  const $ = id => document.getElementById(id);
  const canvas = $("c"), ctx = canvas.getContext("2d");
  const wrap = $("boardwrap"), overlay = $("overlay");
  let cell = 20, size = 400;

  // ---------- Estado ----------
  let snake, dir, queue, pending, score, fruit, state, interval, acc, last = 0;
  let headFrom = null, tailFrom = null, ghost = null;     // usados na animação entre passos
  // Fração do passo a partir da qual uma virada é aplicada na hora (menor = mais responsivo)
  const EARLY = 0.35;
  let colorIdx = 0, eaten = {}, best = 0;
  try { best = parseInt(localStorage.getItem(BEST_KEY) || "0", 10) || 0; } catch (e) {}

  function updateHud(){
    $("hScore").textContent = score;
    $("hBest").textContent = best;
    $("hLen").textContent = snake.length;
    $("hSpd").textContent = (1000 / interval).toFixed(1) + "/s";
  }

  function reset(startMoving){
    snake = [{x: CFG.start.x, y: CFG.start.y}];
    pending = 2;                 // cresce até 3 segmentos ao andar (sem dar ponto)
    dir = {x: 0, y: 0};
    queue = [];
    score = 0; eaten = {};
    state = "idle";              // parada até receber comando
    interval = CFG.interval_start;
    acc = 0;
    headFrom = {x: CFG.start.x, y: CFG.start.y};
    tailFrom = {x: CFG.start.x, y: CFG.start.y};
    ghost = null;
    placeFruit(null);
    overlay.hidden = true;
    updateHud();
    if (startMoving) setDir(1, 0);
  }

  function placeFruit(prevName){
    const occ = new Set(snake.map(s => s.x + "," + s.y));
    const free = [];
    for (let y = 0; y < ROWS; y++) for (let x = 0; x < COLS; x++) {
      const k = x + "," + y;
      if (!stones.has(k) && !occ.has(k)) free.push({x, y});
    }
    if (!free.length) return false;
    const pos = free[Math.floor(Math.random() * free.length)];
    const opts = CFG.frutas.filter(f => f.nome !== prevName);
    const f = opts[Math.floor(Math.random() * opts.length)];
    fruit = {x: pos.x, y: pos.y, nome: f.nome, emoji: f.emoji, cor: f.cor};
    return true;
  }

  function setDir(dx, dy){
    if (state === "over") return;
    if (state === "idle") {
      dir = {x: dx, y: dy};
      state = "playing";
      queue = [];
      acc = interval;            // primeiro passo imediato
      return;
    }
    const ref = queue.length ? queue[queue.length - 1] : dir;
    if (ref.x === dx && ref.y === dy) return;          // mesma direção
    if (ref.x === -dx && ref.y === -dy) return;        // retorno de 180°
    if (queue.length < 2) queue.push({x: dx, y: dy});
  }

  function nextColor(){
    colorIdx = (colorIdx + 1) % CFG.cores.length;
    $("sw").style.background = CFG.cores[colorIdx].main;
  }

  function gameOver(reason, win){
    state = "over";
    if (score > best) {
      best = score;
      try { localStorage.setItem(BEST_KEY, String(best)); } catch (e) {}
    }
    updateHud();
    $("ovTitle").textContent = win ? "🏆 Você venceu!" : "💀 Fim de Jogo";
    $("ovReason").textContent = reason;
    $("ovScore").textContent = score + (score === 1 ? " ponto" : " pontos");
    $("ovBest").textContent = "Recorde: " + best;
    const parts = CFG.frutas.filter(f => eaten[f.nome]).map(f => f.emoji + "×" + eaten[f.nome]);
    $("ovEaten").textContent = parts.join("  ") || "Nenhuma fruta desta vez…";
    overlay.hidden = false;
  }

  // a = progresso (0..1) do passo atual no momento em que o próximo é executado
  function step(a){
    if (queue.length) dir = queue.shift();
    const head = snake[0];
    const nx = head.x + dir.x, ny = head.y + dir.y;

    if (nx < 0 || ny < 0 || nx >= COLS || ny >= ROWS)
      return gameOver("Você bateu na borda da tela!");
    if (stones.has(nx + "," + ny))
      return gameOver("Você bateu em uma pedra do labirinto!");

    const willEat = fruit && fruit.x === nx && fruit.y === ny;
    const growing = pending > 0 || willEat;
    const body = growing ? snake : snake.slice(0, -1);   // a ponta da cauda libera a casa ao andar
    if (body.some(s => s.x === nx && s.y === ny))
      return gameOver("Você mordeu o próprio corpo!");

    // guarda onde cabeça e cauda estão DESENHADAS agora, para a animação continuar sem saltos
    const L = snake[snake.length - 1], H0 = snake[0];
    tailFrom = {x: L.x + (tailFrom.x - L.x) * (1 - a), y: L.y + (tailFrom.y - L.y) * (1 - a)};
    headFrom = {x: headFrom.x + (H0.x - headFrom.x) * a, y: headFrom.y + (H0.y - headFrom.y) * a};
    snake.unshift({x: nx, y: ny});

    if (willEat) {
      ghost = {x: fruit.x, y: fruit.y, emoji: fruit.emoji, cor: fruit.cor};
      score += 1;
      eaten[fruit.nome] = (eaten[fruit.nome] || 0) + 1;
      pending += 1;
      interval = Math.max(CFG.interval_min, CFG.interval_start - CFG.interval_step * score);
    }
    if (pending > 0) pending--; else snake.pop();

    if (willEat && !placeFruit(fruit.nome)) {
      updateHud();
      return gameOver("Parabéns! Você preencheu todo o labirinto!", true);
    }
    updateHud();
  }

  // ---------- Desenho ----------
  function rr(x, y, w, h, r){
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  function draw(ts){
    ctx.clearRect(0, 0, size, size);

    // progresso (0..1) entre o passo anterior e o próximo, usado para animar
    const al = state === "playing" ? Math.min(1, Math.max(0, acc / interval)) : 1;

    // chão xadrez
    for (let y = 0; y < ROWS; y++) for (let x = 0; x < COLS; x++) {
      ctx.fillStyle = ((x + y) & 1) ? "#14213d" : "#182848";
      ctx.fillRect(x * cell, y * cell, cell + 0.5, cell + 0.5);
    }

    // pedras
    for (const s of stoneList) {
      const px = s.x * cell, py = s.y * cell;
      rr(px + 1, py + 1, cell - 2, cell - 2, cell * 0.22);
      ctx.fillStyle = "#64748b"; ctx.fill();
      rr(px + cell * 0.14, py + cell * 0.12, cell * 0.72, cell * 0.42, cell * 0.16);
      ctx.fillStyle = "rgba(226,232,240,.28)"; ctx.fill();
      rr(px + 1, py + 1, cell - 2, cell - 2, cell * 0.22);
      ctx.strokeStyle = "#334155"; ctx.lineWidth = 1.5; ctx.stroke();
    }

    // fruta
    if (fruit) {
      const p = 1 + 0.08 * Math.sin(ts / 220);
      const cx = (fruit.x + 0.5) * cell, cy = (fruit.y + 0.5) * cell;
      ctx.fillStyle = fruit.cor + "33";
      ctx.beginPath(); ctx.arc(cx, cy, cell * 0.5 * p, 0, Math.PI * 2); ctx.fill();
      ctx.font = Math.floor(cell * 0.78 * p) + 'px "Apple Color Emoji","Segoe UI Emoji","Noto Color Emoji",sans-serif';
      ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillStyle = "#fff";
      ctx.fillText(fruit.emoji, cx, cy + cell * 0.04);
    }

    // fruta recém-comida encolhe enquanto a cabeça (suavizada) chega nela
    if (ghost) {
      if (al < 0.75) {
        const gs = 1 - al / 0.75;
        ctx.font = Math.floor(cell * 0.78 * gs) + 'px "Apple Color Emoji","Segoe UI Emoji","Noto Color Emoji",sans-serif';
        ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.fillStyle = "#fff";
        ctx.fillText(ghost.emoji, (ghost.x + 0.5) * cell, (ghost.y + 0.5) * cell + cell * 0.04);
      } else ghost = null;
    }

    // cobrinha
    const col = CFG.cores[colorIdx];
    ctx.lineCap = "round"; ctx.lineJoin = "round";
    // pontos do corpo no centro das casas; cabeça e cauda deslizam entre os passos
    const cen = s => ({x: (s.x + 0.5) * cell, y: (s.y + 0.5) * cell});
    const pts = snake.map(cen);
    if (pts.length > 1) {
      const hf = cen(headFrom), tf = cen(tailFrom);
      pts[0] = {x: hf.x + (pts[0].x - hf.x) * al, y: hf.y + (pts[0].y - hf.y) * al};
      const e = pts[pts.length - 1];
      pts.push({x: e.x + (tf.x - e.x) * (1 - al), y: e.y + (tf.y - e.y) * (1 - al)});
      // caminho com curvas suaves nas esquinas
      ctx.beginPath();
      ctx.moveTo(pts[0].x, pts[0].y);
      for (let i = 1; i < pts.length - 1; i++) {
        const mx = (pts[i].x + pts[i + 1].x) / 2, my = (pts[i].y + pts[i + 1].y) / 2;
        ctx.quadraticCurveTo(pts[i].x, pts[i].y, mx, my);
      }
      const lp = pts[pts.length - 1];
      ctx.lineTo(lp.x, lp.y);
      ctx.strokeStyle = col.main; ctx.lineWidth = cell * 0.72; ctx.stroke();
      ctx.globalAlpha = 0.35; ctx.strokeStyle = col.light; ctx.lineWidth = cell * 0.28; ctx.stroke();
      ctx.globalAlpha = 1;
    }
    const hx = pts[0].x, hy = pts[0].y;
    ctx.fillStyle = col.main;
    ctx.beginPath(); ctx.arc(hx, hy, cell * 0.42, 0, Math.PI * 2); ctx.fill();
    // olhos
    let fx = dir.x, fy = dir.y;
    if (!fx && !fy) fx = 1;
    const px = -fy, py = fx;
    for (const sgn of [-1, 1]) {
      const ex = hx + fx * cell * 0.14 + px * sgn * cell * 0.19;
      const ey = hy + fy * cell * 0.14 + py * sgn * cell * 0.19;
      ctx.fillStyle = "#fff";
      ctx.beginPath(); ctx.arc(ex, ey, cell * 0.13, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#0f172a";
      ctx.beginPath(); ctx.arc(ex + fx * cell * 0.05, ey + fy * cell * 0.05, cell * 0.065, 0, Math.PI * 2); ctx.fill();
    }

    // dica quando parada
    if (state === "idle") {
      const bh = cell * 1.9;
      ctx.fillStyle = "rgba(2,6,23,.72)";
      ctx.fillRect(0, size - bh, size, bh);
      ctx.fillStyle = "#e2e8f0";
      ctx.font = "600 " + Math.max(11, Math.floor(cell * 0.6)) + "px -apple-system,Segoe UI,Roboto,sans-serif";
      ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText("Aperte uma seta/WASD ou 🚀 para começar", size / 2, size - bh * 0.5);
    }
  }

  // ---------- Loop ----------
  function frame(ts){
    if (!last) last = ts;
    const dt = Math.min(ts - last, 100);
    last = ts;
    if (state === "playing") {
      acc += dt;
      // passos normais, no ritmo da velocidade atual
      while (acc >= interval && state === "playing") { acc -= interval; step(1); }
      // virada pedida: não espera o fim do passo, aplica assim que passa de EARLY
      if (state === "playing" && queue.length && acc >= interval * EARLY) {
        const a = acc / interval;
        acc = 0;
        step(a);
      }
    }
    draw(ts);
    requestAnimationFrame(frame);
  }

  // ---------- Layout responsivo ----------
  function fit(){
    try {
      const fe = window.frameElement;
      if (fe) fe.style.height = ($("app").offsetHeight + 6) + "px";
    } catch (e) {}
  }
  function resize(){
    const avail = $("app").clientWidth - 20;
    cell = Math.max(10, Math.floor(Math.min(avail, 520) / COLS));
    size = cell * COLS;
    wrap.style.width = (size + 4) + "px";
    const dpr = window.devicePixelRatio || 1;
    canvas.style.width = size + "px"; canvas.style.height = size + "px";
    canvas.width = Math.round(size * dpr); canvas.height = Math.round(size * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    fit();
  }
  window.addEventListener("resize", resize);

  // ---------- Teclado ----------
  const DIRS = {
    ArrowUp: [0,-1], w: [0,-1], W: [0,-1],
    ArrowDown: [0,1], s: [0,1], S: [0,1],
    ArrowLeft: [-1,0], a: [-1,0], A: [-1,0],
    ArrowRight: [1,0], d: [1,0], D: [1,0]
  };
  function handleKey(e, inParent){
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (inParent) {
      const t = e.target;
      if (t && t.closest && t.closest("input,textarea,select,[contenteditable='true']")) return;
      if (e.key === "Enter" && t && t.closest && t.closest("button,summary,a,[role='button'],[role='tab']")) return;
    }
    const k = e.key;
    if (DIRS[k]) { setDir(DIRS[k][0], DIRS[k][1]); e.preventDefault(); }
    else if (k === "c" || k === "C") { if (!e.repeat) nextColor(); e.preventDefault(); }
    else if (k === "Enter") { if (!e.repeat) reset(false); e.preventDefault(); }
  }
  window.addEventListener("keydown", e => handleKey(e, false));

  // Como o iframe é do mesmo domínio, também escutamos a página inteira
  // (assim as teclas funcionam sem precisar clicar dentro do jogo).
  const parentHandler = e => handleKey(e, true);
  try {
    const P = window.parent;
    if (P.__cobraKeyHandler) P.document.removeEventListener("keydown", P.__cobraKeyHandler, true);
    P.__cobraKeyHandler = parentHandler;
    P.document.addEventListener("keydown", parentHandler, true);
    window.addEventListener("pagehide", () => {
      try { P.document.removeEventListener("keydown", parentHandler, true); } catch (e) {}
    });
  } catch (e) {}

  // ---------- Touch / mouse ----------
  const DNAMES = {up: [0,-1], down: [0,1], left: [-1,0], right: [1,0]};
  document.querySelectorAll(".b[data-d]").forEach(btn => {
    btn.addEventListener("pointerdown", e => {
      e.preventDefault();
      const d = DNAMES[btn.dataset.d];
      setDir(d[0], d[1]);
    });
  });
  $("btnStart").addEventListener("pointerdown", e => { e.preventDefault(); reset(true); });
  $("btnColor").addEventListener("pointerdown", e => { e.preventDefault(); nextColor(); });
  $("ovBtn").addEventListener("click", () => reset(true));

  // deslizar o dedo sobre o tabuleiro
  let sx = null, sy = null;
  wrap.addEventListener("pointerdown", e => { if (e.target === canvas) { sx = e.clientX; sy = e.clientY; } });
  wrap.addEventListener("pointermove", e => {
    if (sx === null) return;
    const dx = e.clientX - sx, dy = e.clientY - sy;
    if (Math.max(Math.abs(dx), Math.abs(dy)) < 22) return;
    if (Math.abs(dx) > Math.abs(dy)) setDir(dx > 0 ? 1 : -1, 0); else setDir(0, dy > 0 ? 1 : -1);
    sx = e.clientX; sy = e.clientY;
  });
  const endSwipe = () => { sx = sy = null; };
  wrap.addEventListener("pointerup", endSwipe);
  wrap.addEventListener("pointercancel", endSwipe);
  wrap.addEventListener("pointerleave", endSwipe);

  // ---------- Início ----------
  nextColor(); colorIdx = 0; $("sw").style.background = CFG.cores[0].main;
  reset(false);
  resize();
  try { $("app").focus({preventScroll: true}); } catch (e) {}
  requestAnimationFrame(frame);
})();
</script>
</body>
</html>
"""

html = GAME_HTML.replace(
    "__CONFIG__", json.dumps(CONFIG, ensure_ascii=False).replace("</", "<\\/")
)

# --------------------------------------------------------------------------- #
# Interface Streamlit
# --------------------------------------------------------------------------- #
st.markdown("# 🐍 Labirinto das Cobrinhas")
st.markdown(
    '<p class="sub">Coma frutas, desvie das pedras e não bata nas bordas!</p>',
    unsafe_allow_html=True,
)

components.html(html, height=900, scrolling=False)

with st.expander("📊 Dados e métricas do jogo"):
    c1, c2, c3 = st.columns(3)
    c1.metric("Pedras no labirinto", len(df_pedras))
    c2.metric("Casas livres", COLS * ROWS - len(df_pedras))
    c3.metric(
        "Velocidade (início → máx.)",
        f"{1000 / INTERVAL_START_MS:.1f} → {1000 / INTERVAL_MIN_MS:.1f} casas/s",
    )

    tab_vel, tab_fru, tab_cor, tab_ped = st.tabs(["Velocidade", "Frutas", "Cores", "Pedras"])
    with tab_vel:
        st.caption("Cada fruta comida reduz o intervalo entre os passos (a cobrinha fica mais rápida).")
        st.line_chart(df_velocidade.set_index("frutas")["casas_por_segundo"])
        st.dataframe(df_velocidade, hide_index=True)
    with tab_fru:
        st.caption("Cada fruta vale 1 ponto e aumenta o tamanho da cobrinha em 1 segmento.")
        st.dataframe(df_frutas, hide_index=True)
    with tab_cor:
        st.dataframe(df_cores, hide_index=True)
    with tab_ped:
        st.dataframe(df_pedras, hide_index=True)

st.caption("Teclado: setas/WASD movem · C troca a cor · Enter reinicia. No celular, use os botões ou deslize no tabuleiro.")
