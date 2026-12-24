// Teste de navegador da promoção de peão no tabuleiro (aba Jogar e aba Estudo).
// Uso: node tabuleiro/tests/promocao.cjs  (precisa do pacote "playwright" com Chromium instalado)
// Sai com código 0 se tudo passar; imprime o motivo e sai com 1 na primeira falha.
const path = require('path');
const { chromium } = require('playwright');

const URL = 'file://' + path.resolve(__dirname, '..', 'tabuleiro.html');
const sq = t => 'abcdefgh'.indexOf(t[0]) + 8 * (+t[1] - 1);
// Brancas chegam a b7 e o peão captura em a8 (promoção com captura) no 5º lance
const ATE_PROMOVER = ['a2a4', 'b7b5', 'a4b5', 'a7a6', 'b5a6', 'c8b7', 'a6b7', 'b8c6'];

function check(cond, msg) { if (!cond) { console.error('FALHOU: ' + msg); process.exit(1); } }

async function clickMove(pg, u) {
  await pg.click(`#board .sq[data-sq="${sq(u.slice(0, 2))}"]`);
  await pg.click(`#board .sq[data-sq="${sq(u.slice(2, 4))}"]`);
}
const picker = pg => pg.evaluate(() => {
  const box = document.getElementById('promoPick'), r = box.getBoundingClientRect();
  const btns = [...box.querySelectorAll('button')].map(b => { const q = b.getBoundingClientRect(); return { p: b.dataset.promo, x: q.x, y: q.y, w: q.width }; });
  return { visible: !box.hidden && r.width > 0, btns, board: JSON.parse(JSON.stringify(document.getElementById('board').getBoundingClientRect())) };
});
const pieceAt = (pg, t) => pg.evaluate(s => { const e = document.querySelector(`#board .sq[data-sq="${s}"] .pc`); return e ? e.className.replace('pc ', '') : ''; }, sq(t));

async function playUntilPromotion(pg, flipped) {
  await pg.goto(URL);
  await pg.click('#tPlay');
  await pg.selectOption('#selSide', '0');
  if (flipped) await pg.click('#bFlip');
  for (const u of ATE_PROMOVER) await clickMove(pg, u);
  await clickMove(pg, 'b7a8');
}

(async () => {
  const br = await chromium.launch();
  for (const vp of [{ width: 1400, height: 900 }, { width: 390, height: 844 }]) {
    for (const flipped of [false, true]) {
      const tag = `${vp.width}px${flipped ? ', tabuleiro girado' : ''}`;
      const pg = await br.newPage({ viewport: vp });
      const errs = []; pg.on('pageerror', e => errs.push(e.message));
      await playUntilPromotion(pg, flipped);
      let st = await picker(pg);
      check(st.visible, `[${tag}] o seletor de promoção não apareceu`);
      check(st.btns.map(b => b.p).join('') === 'qrbn', `[${tag}] opções erradas: ${st.btns.map(b => b.p)}`);
      // Fica sobre o tabuleiro, na coluna da casa a8, dentro da área visível
      const cell = st.board.width / 8, colX = st.board.x + (flipped ? 7 : 0) * cell;
      for (const b of st.btns) {
        check(Math.abs(b.x - colX) < 2, `[${tag}] botão ${b.p} fora da coluna a (x=${b.x}, esperado ${colX})`);
        check(b.y >= st.board.y - 1 && b.y + b.w <= st.board.y + st.board.height + 1, `[${tag}] botão ${b.p} fora do tabuleiro`);
      }
      // O peão ainda não se mexeu enquanto a escolha está aberta
      check(await pieceAt(pg, 'b7') === 'wP', `[${tag}] o peão saiu de b7 antes da escolha`);
      // Esc cancela
      await pg.keyboard.press('Escape');
      st = await picker(pg);
      check(!st.visible, `[${tag}] Esc não fechou o seletor`);
      check(await pieceAt(pg, 'b7') === 'wP', `[${tag}] cancelar moveu o peão`);
      // Escolher cavalo (sub-promoção)
      await clickMove(pg, 'b7a8');
      await pg.click('#promoPick button[data-promo="n"]');
      check(await pieceAt(pg, 'a8') === 'wN', `[${tag}] promoção para cavalo não pôs cavalo em a8 (achou ${await pieceAt(pg, 'a8')})`);
      check(!(await picker(pg)).visible, `[${tag}] seletor ficou aberto depois da escolha`);
      const lances = await pg.textContent('#playMoves');
      check(lances.includes('bxa8=N'), `[${tag}] lance não anotado como bxa8=N: ${lances}`);
      check(errs.length === 0, `[${tag}] erros de JS: ${errs.join('; ')}`);
      await pg.close();
    }
  }
  // Aba Estudo: pretas promovem em e1 a partir de uma FEN, escolhendo dama
  const pg = await br.newPage({ viewport: { width: 1400, height: 900 } });
  const errs = []; pg.on('pageerror', e => errs.push(e.message));
  await pg.goto(URL);
  await pg.click('#tStudy');
  await pg.click('#importBox summary');
  await pg.fill('#sImport', '7k/8/8/8/8/8/4p3/K7 b - - 0 1');
  await pg.click('#sLoad');
  await clickMove(pg, 'e2e1');
  const st = await picker(pg);
  check(st.visible && st.btns.length === 4, '[Estudo] o seletor de promoção não apareceu');
  const cell = st.board.width / 8;
  check(Math.abs(st.btns[0].y - (st.board.y + 7 * cell)) < 2, '[Estudo] a dama não está na casa e1');
  check(st.btns[3].y < st.btns[0].y, '[Estudo] as opções das pretas deviam subir a partir de e1');
  await pg.click('#promoPick button[data-promo="q"]');
  check(await pieceAt(pg, 'e1') === 'bQ', '[Estudo] promoção para dama não pôs dama preta em e1');
  check(errs.length === 0, `[Estudo] erros de JS: ${errs.join('; ')}`);
  // Layout pedido pelo Lucas (2026-12-11): abas Estudo, Jogar, Contra o Stockfish; o Estudo abre primeiro,
  // com a sugestão da Luna oficial ligada e o checkbox acima da montagem de posição
  const pg2 = await br.newPage({ viewport: { width: 1400, height: 900 } });
  await pg2.goto(URL);
  const lay = await pg2.evaluate(() => ({
    tabs: [...document.querySelectorAll('[role=tab]')].map(t => t.id + (t.getAttribute('aria-selected') === 'true' ? '*' : '')).join(' '),
    hint: document.getElementById('chkHint').checked,
    depthSel: !!document.getElementById('selHintDepth'),
    above: document.getElementById('chkHint').getBoundingClientRect().y < document.getElementById('palette').getBoundingClientRect().y,
  }));
  check(lay.tabs === 'tStudy* tPlay tSf tTac', `abas fora da ordem ou aba inicial errada: ${lay.tabs}`);
  check(lay.hint, 'a sugestão da Luna devia vir marcada');
  check(!lay.depthSel, 'só a sugestão da Luna oficial devia existir (sem escolha de profundidade)');
  check(lay.above, 'o checkbox da sugestão devia ficar acima da paleta de peças');
  // Sem espera artificial (pedido do Lucas, 2026-12-11): com a Luna de brancas, o 1.e4 fixo sai na hora
  await pg2.click('#tPlay');
  await pg2.selectOption('#selSide', '-1');
  const t0 = Date.now();
  await pg2.waitForFunction(() => window.__tab.play.b.stack.length >= 1, null, { timeout: 15000 });
  const dt = Date.now() - t0;
  check(dt < 3000, `o primeiro lance fixo da Luna levou ${dt} ms`);
  check(await pieceAt(pg2, 'e4') === 'wP', 'o primeiro lance da Luna de brancas devia ser 1.e4');
  await br.close();
  console.log('ok: primeiro lance da Luna sem espera; layout do Estudo; promoção na aba Jogar (4 combinações de tela e orientação) e na aba Estudo');
})().catch(e => { console.error(e); process.exit(1); });
