// Teste de navegador: guardar e retomar, "Rever partida", barra de vantagem sem avaliação de outra posição,
// en passant da FEN importada, seta em "Tentar de novo" e contraste das marcas (avaliação de design e UX de 2026-12-24).
// Uso: node tabuleiro/tests/retomar.cjs  (precisa do pacote "playwright" com Chromium instalado)
const path = require('path');
const { chromium } = require('playwright');

const URL = 'file://' + path.resolve(__dirname, '..', 'tabuleiro.html');
const sq = t => 'abcdefgh'.indexOf(t[0]) + 8 * (+t[1] - 1);
function check(cond, msg) { if (!cond) throw new Error('FALHOU: ' + msg); }
const tap = (pg, t) => pg.tap(`#board .sq[data-sq="${sq(t)}"]`);
const mv = async (pg, a, b) => { await tap(pg, a); await tap(pg, b); };
const pieceAt = (pg, t) => pg.evaluate(s => { const e = document.querySelector(`#board .sq[data-sq="${s}"] .pc`); return e ? e.className.replace('pc ', '') : ''; }, sq(t));
const text = (pg, s) => pg.evaluate(x => document.querySelector(x).textContent.trim(), s);
const bottomFile = pg => pg.evaluate(() => document.querySelector('#board .coord.f').textContent); // 'a' = brancas embaixo
const bar = pg => pg.evaluate(() => { const b = document.getElementById('evalBar'); return b.style.visibility === 'hidden' ? null : b.querySelector('.num').textContent; });
const sans = (pg, box) => pg.evaluate(b => [...document.querySelectorAll(b + ' .mv')].map(e => e.textContent), box);
const lunaMoved = (pg, n) => pg.waitForFunction(k => __tab.play.sans.length >= k && !__tab.play.thinking, n, { timeout: 60000 });
const importar = async (pg, t) => { await pg.evaluate(() => { document.getElementById('importBox').open = true; }); await pg.fill('#sImport', t); await pg.tap('#sLoad'); };

const TESTS = {
  async partida(pg) {
    await pg.goto(URL);
    check(await pg.evaluate(() => __tab.mode) === 'study' && await pg.isHidden('#resumeNote'), 'primeira visita: Estudo, sem aviso');
    await pg.tap('#tPlay'); await pg.selectOption('#selDepth', '3'); await pg.selectOption('#selSide', '-1');
    await lunaMoved(pg, 1); await mv(pg, 'e7', 'e5'); await lunaMoved(pg, 3);
    const antes = await sans(pg, '#playMoves');
    await pg.reload();
    check(await pg.evaluate(() => __tab.mode) === 'play', 'volta na aba Jogar');
    check(JSON.stringify(await sans(pg, '#playMoves')) === JSON.stringify(antes), 'mesmos lances depois de recarregar');
    check(await bottomFile(pg) === 'h', 'pretas embaixo depois de recarregar');
    check(await pg.inputValue('#selDepth') === '3' && await pg.inputValue('#selSide') === '-1', 'força e lado mantidos');
    check((await text(pg, '#resumeNote')).includes('lance 2'), 'aviso de retomada: ' + await text(pg, '#resumeNote'));
    // Recarregar enquanto a Luna pensa: ela volta a calcular
    await mv(pg, 'b8', 'c6');
    check(await pg.isHidden('#resumeNote'), 'aviso some no primeiro toque');
    await pg.reload(); await lunaMoved(pg, 5);
    // Abrir no Estudo no meio da partida: todos os lances, no lance atual
    await pg.tap('#bToStudy');
    check(await text(pg, '#nLbl') === '5/5' && await bottomFile(pg) === 'h', 'partida em andamento no Estudo: ' + await text(pg, '#nLbl'));
    check((await sans(pg, '#studyMoves')).join(' ') === (await pg.evaluate(() => __tab.play.sans.join(' '))), 'lances iguais no Estudo');
    // A Luna responde com outra aba aberta e isso também fica guardado
    await pg.tap('#tPlay'); await mv(pg, 'a7', 'a6'); await pg.tap('#tSf'); await lunaMoved(pg, 7); await pg.reload();
    check(await pg.evaluate(() => __tab.mode) === 'sf' && await pg.evaluate(() => __tab.play.sans.length) === 7, 'lance da Luna em segundo plano guardado');
    // Desistir, rever e não contar duas vezes
    await pg.tap('#tPlay'); check(await pg.isHidden('#bReview'), 'sem "Rever partida" antes do fim');
    await pg.tap('#bResign'); await pg.tap('#bResign');
    const placar = await text(pg, '#scoreBox');
    await pg.reload();
    check(await text(pg, '#scoreBox') === placar && placar.includes('1V'), 'placar contado uma vez: ' + await text(pg, '#scoreBox'));
    check(await pg.isVisible('#bReview'), '"Rever partida" no fim');
    const y = await pg.evaluate(() => { scrollTo(0, 0); return document.getElementById('bReview').getBoundingClientRect().bottom; });
    check(y <= 785, '"Rever partida" na primeira tela: ' + y);
    await pg.tap('#bReview');
    check(await text(pg, '#nLbl') === '0/7' && await pg.isHidden('#bReview'), 'revisão começa do início: ' + await text(pg, '#nLbl'));
    await pg.tap('#nNext'); check(await pieceAt(pg, 'e4') === 'wP', 'avança na revisão');
    // Desfazer depois de recarregar tira o resultado do placar
    await pg.tap('#tPlay'); await pg.tap('#bUndo');
    check((await text(pg, '#scoreBox')).includes('0V'), 'voltar lance tira o resultado: ' + await text(pg, '#scoreBox'));
  },
  async estudo(pg) {
    await pg.goto(URL); await pg.uncheck('#chkHint');
    await importar(pg, '1. e4 e5 2. Nf3 Nc6 3. Bb5 a6');
    for (let i = 0; i < 3; i++) await pg.tap('#nNext');
    await mv(pg, 'd7', 'd6');
    await pg.reload();
    check(await text(pg, '#nLbl') === '4/4' && !(await pg.isChecked('#chkHint')), 'variante retomada: ' + await text(pg, '#nLbl'));
    await pg.tap('#sBackGame');
    check(await text(pg, '#nLbl') === '3/6', 'volta à partida importada depois de recarregar: ' + await text(pg, '#nLbl'));
    // FEN com en passant e número do lance
    const fen = '3r1rk1/2p1qppp/1p6/pBnpP3/2Q1bP2/2P1B3/PRP3PP/3R2K1 w - d6 0 18';
    await importar(pg, fen);
    await pg.evaluate(() => { navigator.clipboard.writeText = t => { window.__copiado = t; return Promise.resolve(); }; });
    await pg.tap('#sCopyFen'); check(await pg.evaluate(() => window.__copiado) === fen, 'FEN igual: ' + await pg.evaluate(() => window.__copiado));
    await pg.fill('#studySan', 'exd6'); await pg.tap('#studySanGo');
    check(await pieceAt(pg, 'd6') === 'wP' && await pieceAt(pg, 'd5') === '', 'en passant da FEN');
    check(await text(pg, '#studyMoves .n') === '18.', 'numeração a partir da FEN: ' + await text(pg, '#studyMoves .n'));
    await pg.reload(); check(await pieceAt(pg, 'd6') === 'wP', 'en passant retomado');
    // Casa de en passant sem peão para capturar é ignorada
    await importar(pg, '4k3/8/8/4P3/8/8/8/4K3 w - d6 0 1');
    check(!(await pg.evaluate(() => { document.getElementById('sCopyFen').click(); return new Promise(r => setTimeout(() => r(document.getElementById('studyStatus').textContent), 50)); })).includes('d6'), 'en passant impossível ignorado');
    await pg.fill('#studySan', 'exd6'); await pg.tap('#studySanGo'); check(await pieceAt(pg, 'd6') === '', 'exd6 sem peão recusado');
    // Montagem pela metade
    await pg.tap('#sEdit'); await pg.tap('#sClear'); await pg.tap('#palette [data-tool=Q]'); await tap(pg, 'd4'); await pg.reload();
    check(await pieceAt(pg, 'd4') === 'wQ' && await pg.getAttribute('#sEdit', 'aria-pressed') === 'true', 'montagem retomada');
  },
  async barra(pg) {
    await pg.goto(URL);
    // Replay com avaliação na barra e depois Estudo sem sugestão: a barra não pode ficar com a do replay
    await pg.uncheck('#chkHint'); await pg.tap('#tSf'); await pg.evaluate(() => { const s = document.getElementById('slider'); s.value = 40; s.oninput({ target: s }); });
    check(await bar(pg) !== null, 'barra no replay');
    await pg.reload(); check(await text(pg, '#plyLbl').then(t => t.startsWith('40/')), 'replay retomado no lance: ' + await text(pg, '#plyLbl'));
    await pg.tap('#tStudy'); check(await bar(pg) === null, 'barra do replay não aparece no Estudo');
    // Mate: "#" no fim, e vazia com o tabuleiro limpo
    await importar(pg, '6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1'); await pg.check('#chkHint');
    await pg.waitForFunction(() => document.querySelector('#evalBar .num').textContent === 'M1', null, { timeout: 60000 });
    await mv(pg, 'a1', 'a8'); check(await bar(pg) === '#', 'mate no tabuleiro: ' + await bar(pg));
    await pg.tap('#sEdit'); await pg.tap('#sClear'); check(await bar(pg) === null, 'tabuleiro vazio sem avaliação: ' + await bar(pg));
  },
  async taticas(pg) {
    await pg.goto(URL); await pg.tap('#tTac');
    const errar = async () => {
      const u = await pg.evaluate(() => __tab.tac.b.legalMoves().find(m => !m.promo && !__tab.tac.pos.bm.includes(m.uci)).uci);
      await mv(pg, u.slice(0, 2), u.slice(2, 4));
    };
    const seta = () => pg.evaluate(() => document.getElementById('arrow').innerHTML.length > 0);
    await pg.tap('#tacSolve'); check(await seta(), 'ver solução mostra a seta');
    await errar(); await pg.tap('#tacRetry'); check(!(await seta()), '"Tentar de novo" esconde a seta');
    await pg.tap('#tacNext'); await errar();
    const antes = await pg.evaluate(() => [__tab.tac.pos.fen, __tab.tac.k, document.getElementById('tacStatus').textContent, document.getElementById('tacScore').textContent]);
    check(antes[3].includes('0 de 1'), 'placar: ' + antes[3]);
    await pg.reload();
    const depois = await pg.evaluate(() => [__tab.tac.pos.fen, __tab.tac.k, document.getElementById('tacStatus').textContent, document.getElementById('tacScore').textContent]);
    check(JSON.stringify(antes) === JSON.stringify(depois), 'tática retomada: ' + JSON.stringify([antes, depois]));
    // Tática das pretas continua com as pretas embaixo ao abrir no Estudo
    for (let i = 0; i < 60 && await pg.evaluate(() => __tab.tac.pos.fen.split(' ')[1]) === 'w'; i++) await pg.tap('#tacNext');
    await pg.tap('#tacToStudy'); check(await bottomFile(pg) === 'h', 'pretas embaixo no Estudo');
  },
  // Dados estragados ou proibidos não derrubam a página
  async semDados(pg) {
    const abrir = async v => { await pg.goto(URL); await pg.evaluate(x => localStorage.setItem('luna-estado', x), v); await pg.reload(); };
    for (const v of ['{', 'null', '{"v":1}', '{"v":1,"mode":"play","play":{"moves":["e2e5"],"side":1},"study":{"setup":"x"},"tac":{"order":3},"sf":null}']) {
      await abrir(v);
      await pg.tap('#tStudy'); check(await pieceAt(pg, 'e1') === 'wK', 'tabuleiro inicial com dados ruins: ' + v);
      await pg.tap('#tTac'); check((await text(pg, '#tacStatus')).includes('ache o melhor lance'), 'táticas com dados ruins: ' + v);
    }
    await pg.addInitScript(() => Object.defineProperty(window, 'localStorage', { get() { throw new Error('bloqueado'); } }));
    await pg.goto(URL); await pg.tap('#tPlay');
    check((await text(pg, '#resumeNote')).includes('não deixa guardar') && await pg.isVisible('#resumeNote'), 'aviso quando o app não deixa guardar');
  },
  async marcas(pg) {
    for (const colorScheme of ['light', 'dark']) {
      await pg.emulateMedia({ colorScheme }); await pg.goto(URL); await pg.tap('#tSf');
      const r = await pg.evaluate(() => {
        const rgb = c => c.match(/[\d.]+/g).slice(0, 3).map(Number);
        const lum = c => { const [a, b, d] = rgb(c).map(v => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * a + 0.7152 * b + 0.0722 * d; };
        const ratio = (x, y) => { const [a, b] = [lum(x), lum(y)].sort((p, q) => q - p); return (a + 0.05) / (b + 0.05); };
        const mvEl = document.querySelector('#moveList .mv'), out = {};
        for (const k of 'imb') {
          const n = document.createElement('span'); n.className = 'nag ' + k; mvEl.appendChild(n);
          mvEl.classList.remove('cur'); out[k] = ratio(getComputedStyle(n).color, getComputedStyle(document.querySelector('.panel')).backgroundColor);
          mvEl.classList.add('cur'); out[k + 'Sel'] = ratio(getComputedStyle(n).color, getComputedStyle(mvEl).backgroundColor);
          n.remove();
        }
        return out;
      });
      check(Object.values(r).every(v => v >= 4.5), `contraste das marcas (${colorScheme}): ` + JSON.stringify(r));
    }
  },
};

(async () => {
  const br = await chromium.launch();
  const res = await Promise.allSettled(Object.entries(TESTS).map(async ([nome, f]) => {
    const cx = await br.newContext({ viewport: { width: 412, height: 785 }, isMobile: true, hasTouch: true });
    cx.setDefaultTimeout(15000);
    const pg = await cx.newPage(), errs = []; pg.on('pageerror', e => errs.push(e.message));
    try { await f(pg); check(!errs.length, 'erros na página: ' + errs.join('; ')); } catch (e) { throw new Error(nome + ': ' + e.message); }
  }));
  await br.close();
  const bad = res.filter(r => r.status === 'rejected');
  bad.forEach(r => console.error(r.reason.message));
  if (bad.length) process.exit(1);
  console.log('ok: partida, estudo, replay e táticas retomados; "Rever partida"; barra de vantagem; en passant da FEN; contraste das marcas');
})();
