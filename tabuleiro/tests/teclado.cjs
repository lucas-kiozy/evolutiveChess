// Teste de navegador do tabuleiro por teclado e leitor de tela (S6.10 da revisão de 2026-12-21).
// Uso: node tabuleiro/tests/teclado.cjs  (precisa do pacote "playwright" com Chromium instalado)
// Sai com código 0 se tudo passar; imprime o motivo e sai com 1 na primeira falha.
const path = require('path');
const { chromium } = require('playwright');

const URL = 'file://' + path.resolve(__dirname, '..', 'tabuleiro.html');
const sq = t => 'abcdefgh'.indexOf(t[0]) + 8 * (+t[1] - 1);
function check(cond, msg) { if (!cond) { console.error('FALHOU: ' + msg); process.exit(1); } }
const pieceAt = (pg, t) => pg.evaluate(s => { const e = document.querySelector(`#board .sq[data-sq="${s}"] .pc`); return e ? e.className.replace('pc ', '') : ''; }, sq(t));
const label = (pg, t) => pg.evaluate(s => document.querySelector(`#board .sq[data-sq="${s}"]`).getAttribute('aria-label'), sq(t));
const focused = pg => pg.evaluate(() => { const e = document.activeElement; return e && e.dataset ? e.dataset.sq : null; });

(async () => {
  const br = await chromium.launch();
  for (const flipped of [false, true]) {
    const pg = await br.newPage({ viewport: { width: 1400, height: 900 } });
    const errs = []; pg.on('pageerror', e => errs.push(e.message));
    await pg.goto(URL);
    await pg.click('#tStudy');
    await pg.click('#sStart');
    await pg.click('#sAnalyze');
    if (flipped) await pg.click('#sFlip');
    const tag = flipped ? ' (girado)' : '';

    // Estrutura: 8 linhas com 8 casas, uma só casa no Tab, rótulos em português
    const shape = await pg.evaluate(() => ({
      rows: document.querySelectorAll('#board > [role=row]').length,
      cells: document.querySelectorAll('#board [role=gridcell]').length,
      tabbable: document.querySelectorAll('#board [tabindex="0"]').length,
      w: [...new Set([...document.querySelectorAll('#board .sq')].map(e => Math.round(e.getBoundingClientRect().width)))].length,
    }));
    check(shape.rows === 8 && shape.cells === 64, 'grade 8x8' + tag + ': ' + JSON.stringify(shape));
    check(shape.tabbable === 1, 'uma casa no Tab' + tag);
    check(shape.w === 1, 'casas do mesmo tamanho' + tag);
    check(await label(pg, 'e2') === 'e2, peão branco', 'rótulo de e2' + tag + ': ' + await label(pg, 'e2'));
    check(await label(pg, 'd8') === 'd8, dama preta', 'rótulo de d8' + tag);
    check(await label(pg, 'e4') === 'e4, vazia', 'rótulo de e4' + tag);

    // Teclado: foco em e2, Enter seleciona, seta para cima duas vezes, Enter joga e2e4
    await pg.focus(`#board .sq[data-sq="${sq('e2')}"]`);
    await pg.keyboard.press('Enter');
    check(await focused(pg) === String(sq('e2')), 'foco continua em e2 depois de selecionar' + tag);
    check((await label(pg, 'e4')).includes('destino possível'), 'e4 anunciada como destino' + tag);
    // As setas seguem a tela: com o tabuleiro girado, "para cima" vai para a fileira 1
    const up = flipped ? 'ArrowDown' : 'ArrowUp';
    await pg.keyboard.press(up);
    await pg.keyboard.press(up);
    check(await focused(pg) === String(sq('e4')), 'setas levam a e4' + tag + ': ' + await focused(pg));
    await pg.keyboard.press(' ');
    check(await pieceAt(pg, 'e4') === 'wP', 'e2e4 pelo teclado' + tag);

    // Lance digitado: SAN, com o b minúsculo como coluna e roque com zeros
    for (const [txt, t, pc] of [['e5', 'e5', 'bP'], ['nf3', 'f3', 'wN'], ['Nc6', 'c6', 'bN'], ['Bc4', 'c4', 'wB'], ['b8=Q', null, null]]) {
      await pg.fill('#studySan', txt);
      await pg.press('#studySan', 'Enter');
      if (t) check(await pieceAt(pg, t) === pc, `lance digitado ${txt}` + tag);
      else check((await pg.textContent('#studyStatus')).includes('ilegal'), 'lance ilegal avisado' + tag);
    }
    await pg.fill('#studySan', 'g8f6'); await pg.press('#studySan', 'Enter');
    await pg.fill('#studySan', '0-0'); await pg.press('#studySan', 'Enter');
    check(await pieceAt(pg, 'g1') === 'wK', 'roque digitado com zeros' + tag);
    check(errs.length === 0, 'erros na página' + tag + ': ' + errs.join('; '));
    await pg.close();
  }
  // Aba Jogar: dois humanos, lance digitado
  const pg = await br.newPage({ viewport: { width: 390, height: 844 } });
  const errs = []; pg.on('pageerror', e => errs.push(e.message));
  await pg.goto(URL);
  await pg.click('#tPlay');
  await pg.selectOption('#selSide', '0');
  await pg.fill('#playSan', 'd4'); await pg.press('#playSan', 'Enter');
  await pg.fill('#playSan', 'd5'); await pg.click('#playSanGo');
  check(await pieceAt(pg, 'd4') === 'wP' && await pieceAt(pg, 'd5') === 'bP', 'lances digitados na aba Jogar');
  check(errs.length === 0, 'erros na página (Jogar): ' + errs.join('; '));
  // PGN colado no Estudo (S6.9): cabeçalhos, comentários, variantes e NAGs ignorados
  const pp = await br.newPage({ viewport: { width: 1300, height: 900 } });
  await pp.goto(URL); await pp.click('#tStudy');
  await pp.click('.pgnBox summary');
  await pp.fill('#sPgn', '[Event "x"]\n[White "A"]\n1. e4 {abertura} e5 (1... c5 2. Nf3) 2. Nf3 $1 Nc6 3. Bb5 a6 4. O-O 1-0');
  await pp.click('#sLoadPgn');
  check(await pieceAt(pp, 'g1') === 'wK' && await pieceAt(pp, 'a6') === 'bP' && await pieceAt(pp, 'b5') === 'wB', 'PGN colado');
  check((await pp.textContent('#pgnStatus')).includes('7 meios-lances'), 'status do PGN: ' + await pp.textContent('#pgnStatus'));
  await pp.fill('#sPgn', '[FEN "6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1"]\n1. Ra8#');
  await pp.click('#sLoadPgn');
  check(await pieceAt(pp, 'a8') === 'wR', 'PGN com [FEN]');
  await pp.fill('#sPgn', '1. e4 e5 2. Ke3');
  await pp.click('#sLoadPgn');
  check((await pp.textContent('#pgnStatus')).includes('Lance 2 não reconhecido'), 'PGN ilegal avisado');

  // Replay anotado pelo Stockfish (S6.2): barra, seta, marcas na lista e gráfico clicável
  const pr = await br.newPage({ viewport: { width: 1300, height: 1000 } });
  const errsR = []; pr.on('pageerror', e => errsR.push(e.message));
  await pr.goto(URL); await pr.click('#tSf');
  await pr.click('#bNext');
  const rep = await pr.evaluate(() => ({ bar: document.getElementById('evalBar').style.visibility === 'visible', arrow: document.getElementById('arrow').innerHTML.length > 0,
    chart: !document.getElementById('evalChart').hidden, note: document.getElementById('annNote').textContent }));
  check(rep.bar && rep.arrow && rep.chart && rep.note.includes('Stockfish 16'), 'replay anotado: ' + JSON.stringify(rep));
  const wChart = await pr.evaluate(() => document.querySelector('#evalChart svg').getBoundingClientRect().width);
  await pr.click('#evalChart svg', { position: { x: wChart - 4, y: 40 } });
  const ply = (await pr.textContent('#plyLbl')).split('/');
  check(+ply[1] - +ply[0] <= 1, 'clique no fim do gráfico vai ao fim da partida: ' + ply.join('/'));
  check(errsR.length === 0, 'erros no replay: ' + errsR.join('; '));

  // Barra de vantagem (S6.3): aparece com a sugestão do Estudo e some fora dele
  const pb = await br.newPage({ viewport: { width: 1300, height: 900 } });
  await pb.goto(URL); await pb.click('#tStudy');
  await pb.fill('#sFen', '6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1'); await pb.click('#sLoadFen'); await pb.click('#sAnalyze');
  if (!(await pb.isChecked('#chkHint'))) await pb.check('#chkHint');
  await pb.waitForFunction(() => document.getElementById('evalBar').style.visibility === 'visible', null, { timeout: 60000 });
  const bar = await pb.evaluate(() => [document.getElementById('evalBar').getAttribute('aria-label'), document.querySelector('#evalBar .fill').style.height]);
  check(bar[0] === 'Vantagem: brancas dão mate em 1' && bar[1] === '100%', 'barra de vantagem no mate: ' + bar);
  // Depois de um lance, a barra continua visível (esmaecida) com a avaliação anterior até
  // chegar a nova, e o tabuleiro não muda de tamanho (pedido do Lucas em 2026-12-22)
  const w0 = await pb.evaluate(() => document.getElementById('board').getBoundingClientRect().width);
  await pb.fill('#studySan', 'Rb1'); await pb.press('#studySan', 'Enter');
  const mid = await pb.evaluate(() => ({ vis: document.getElementById('evalBar').style.visibility, stale: document.getElementById('evalBar').classList.contains('stale'), w: document.getElementById('board').getBoundingClientRect().width }));
  check(mid.vis === 'visible' && mid.stale && mid.w === w0, 'barra mantida durante o cálculo e tabuleiro do mesmo tamanho: ' + JSON.stringify(mid) + ' ' + w0);
  await pb.waitForFunction(() => !document.getElementById('evalBar').classList.contains('stale'), null, { timeout: 60000 });
  await pb.click('#tPlay');
  const w1 = await pb.evaluate(() => document.getElementById('board').getBoundingClientRect().width);
  check(await pb.evaluate(() => document.getElementById('evalBar').style.visibility === 'hidden'), 'barra invisível fora do Estudo');
  check(w1 === w0, `tabuleiro do mesmo tamanho entre abas: ${w0} e ${w1}`);
  await br.close();
  console.log('ok: teclado, leitor de tela, lance digitado, PGN colado, replay anotado e barra de vantagem');
})();
