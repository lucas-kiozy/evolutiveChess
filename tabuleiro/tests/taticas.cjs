// Teste de navegador do modo "Ache a tática" (S6.6 da revisão de 2026-12-21).
// Uso: node tabuleiro/tests/taticas.cjs  (precisa do pacote "playwright" com Chromium instalado)
const path = require('path');
const { chromium } = require('playwright');

const URL = 'file://' + path.resolve(__dirname, '..', 'tabuleiro.html');
const sq = t => 'abcdefgh'.indexOf(t[0]) + 8 * (+t[1] - 1);
function check(cond, msg) { if (!cond) { console.error('FALHOU: ' + msg); process.exit(1); } }

(async () => {
  const br = await chromium.launch();
  const pg = await br.newPage({ viewport: { width: 1300, height: 950 } });
  const errs = []; pg.on('pageerror', e => errs.push(e.message));
  await pg.goto(URL);
  await pg.click('#tTac');
  const sizes = await pg.evaluate(() => ({ luna: __tab.TAC.luna.length, lichess: __tab.TAC.lichess.length, wac: __tab.TAC.wac.length }));
  check(sizes.luna > 20 && sizes.lichess > 300 && sizes.wac === 300, 'baralhos: ' + JSON.stringify(sizes));
  check(await pg.evaluate(() => !document.getElementById('pTac').hidden && document.getElementById('pGame').hidden), 'aba visível e replay escondido');

  for (const deck of ['luna', 'lichess', 'wac']) {
    await pg.selectOption('#selDeck', deck);
    // Lance errado primeiro (um legal que não está em bm), depois a solução pelos cliques
    const p = await pg.evaluate(() => ({ bm: __tab.tac.pos.bm, wrong: __tab.tac.b.legalMoves().find(m => ![...__tab.tac.pos.bm, ...(__tab.tac.pos.ok || [])].includes(m.uci)).uci }));
    await pg.click(`#board .sq[data-sq="${sq(p.wrong.slice(0, 2))}"]`); await pg.click(`#board .sq[data-sq="${sq(p.wrong.slice(2, 4))}"]`);
    if (await pg.isVisible('#promoPick')) await pg.click('#promoPick button');
    check((await pg.textContent('#tacStatus')).includes('Tente de novo'), `${deck}: lance errado avisado`);
    await pg.waitForFunction(() => __tab.tac.state === 'solve' && !__tab.tac.b.stack.length); // a peça volta sozinha
    const u = p.bm[0];
    await pg.click(`#board .sq[data-sq="${sq(u.slice(0, 2))}"]`); await pg.click(`#board .sq[data-sq="${sq(u.slice(2, 4))}"]`);
    if (await pg.isVisible('#promoPick')) await pg.click(`#promoPick button[data-promo="${(u[4] || 'q')}"]`);
    check((await pg.textContent('#tacStatus')).startsWith('Certo'), `${deck}: solução aceita (${u}): ` + await pg.textContent('#tacStatus'));
    check(await pg.evaluate(() => document.getElementById('arrow').innerHTML.length > 0), `${deck}: seta da solução`);
    check(await pg.evaluate(() => document.getElementById('evalBar').style.visibility === 'hidden'), `${deck}: sem barra de vantagem (não dá dica)`);
    await pg.click('#tacNext');
    check((await pg.textContent('#tacStatus')).includes('ache o melhor lance'), `${deck}: próxima posição`);
  }
  // Ver solução e filtro de rating
  await pg.selectOption('#selDeck', 'lichess');
  await pg.selectOption('#selBand', '2400-9999');
  const r = await pg.evaluate(() => +__tab.tac.pos.info.match(/rating (\d+)/)[1]);
  check(r >= 2400, 'filtro de rating: ' + r);
  await pg.click('#tacSolve');
  check((await pg.textContent('#tacStatus')).startsWith('Solução:'), 'ver solução');
  // Lance digitado
  await pg.click('#tacNext');
  const san = await pg.evaluate(() => { const m = __tab.tac.b.legalMoves().find(x => x.uci === __tab.tac.pos.bm[0]); return __tab.tac.b.san(m); });
  await pg.fill('#tacSan', san); await pg.press('#tacSan', 'Enter');
  check((await pg.textContent('#tacStatus')).startsWith('Certo'), 'solução digitada');
  check((await pg.textContent('#tacScore')).includes('resolvidas de primeira'), 'placar');
  await pg.click('#tacToStudy');
  check(await pg.evaluate(() => __tab.mode === 'study'), 'abrir no Estudo');
  check(errs.length === 0, 'erros na página: ' + errs.join('; '));
  await br.close();
  console.log('ok: ache a tática (3 baralhos, erro, solução, filtro, lance digitado, Estudo)');
})();
