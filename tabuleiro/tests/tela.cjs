// Teste de navegador da tela do celular (etapa 2 da avaliação de design e UX de 2026-12-24): abas no topo, linha de
// estado e botões colados no tabuleiro, "Desfazer", "Voltar lance" com a Luna pensando e Estudo com as regras valendo.
// Uso: node tabuleiro/tests/tela.cjs  (precisa do pacote "playwright" com Chromium instalado)
const path = require('path');
const { chromium } = require('playwright');

const URL = 'file://' + path.resolve(__dirname, '..', 'tabuleiro.html');
const sq = t => 'abcdefgh'.indexOf(t[0]) + 8 * (+t[1] - 1);
function check(cond, msg) { if (!cond) throw new Error('FALHOU: ' + msg); }
const tap = (pg, t) => pg.tap(`#board .sq[data-sq="${sq(t)}"]`);
const mv = async (pg, a, b) => { await tap(pg, a); await tap(pg, b); };
const pieceAt = (pg, t) => pg.evaluate(s => { const e = document.querySelector(`#board .sq[data-sq="${s}"] .pc`); return e ? e.className.replace('pc ', '') : ''; }, sq(t));
const text = (pg, s) => pg.evaluate(x => document.querySelector(x).textContent.trim(), s);
const lunaMoved = (pg, n) => pg.waitForFunction(k => __tab.play.sans.length >= k && !__tab.play.thinking, n, { timeout: 60000 });
const importar = async (pg, t) => { await pg.evaluate(() => { document.getElementById('importBox').open = true; }); await pg.fill('#sImport', t); await pg.tap('#sLoad'); };
const desfazer = async pg => { check(await pg.isVisible('#undoBar'), 'aviso com "Desfazer"'); await pg.tap('#undoGo'); check(await pg.isHidden('#undoBar'), 'aviso some depois de desfazer'); };

const TESTS = {
  // Em cada aba, das abas aos botões, tudo cabe na primeira tela, e o tabuleiro não muda de lugar nem de tamanho
  async layout(pg) {
    for (const [w, h] of [[412, 785], [360, 640], [1280, 800]]) {
      await pg.setViewportSize({ width: w, height: h }); await pg.goto(URL);
      const boards = new Set();
      for (const [tab, st, bt] of [['tStudy', 'studyStatus', 'studyCtl'], ['tPlay', 'playStatus', 'playCtl'], ['tSf', 'sfStatus', 'replayCtl'], ['tTac', 'tacStatus', 'tacCtl']]) {
        await pg.tap('#' + tab);
        const r = await pg.evaluate(([tab, st, bt]) => {
          scrollTo(0, 0);
          const q = id => document.getElementById(id).getBoundingClientRect(), b = q('board');
          const btns = [...document.querySelectorAll(`#${bt} button, #bFlip`)].filter(e => e.offsetParent);
          return { tabs: q(tab).bottom <= b.top, tabH: q(tab).height, board: [b.left, b.top, b.width].map(Math.round).join(), st: q(st).top >= b.bottom, dist: q(st).top - b.bottom,
            btn: q(bt).bottom, side: document.documentElement.scrollWidth <= innerWidth, minH: Math.min(...btns.map(e => e.getBoundingClientRect().height)),
            linha: new Set(btns.map(e => Math.round(e.getBoundingClientRect().top))).size, corta: btns.filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.id), vazio: !document.getElementById(st).textContent };
        }, [tab, st, bt]);
        boards.add(r.board);
        check(r.tabs && r.tabH <= 60, `${w}px ${tab}: abas em uma linha acima do tabuleiro: ` + JSON.stringify(r));
        check(r.st && r.dist < 50 && !r.vazio, `${w}px ${tab}: estado colado no tabuleiro: ` + JSON.stringify(r));
        check(r.btn <= h && r.side && r.linha === 1 && r.minH >= 44 && !r.corta.length, `${w}px ${tab}: botões na primeira tela: ` + JSON.stringify(r));
      }
      // Na edição, as peças para montar e o tabuleiro inteiro ficam visíveis ao mesmo tempo
      await pg.tap('#tStudy'); await pg.tap('#sEdit');
      const e = await pg.evaluate(() => ({ topo: document.getElementById('board').getBoundingClientRect().top, fim: document.getElementById('palette').getBoundingClientRect().bottom }));
      check(e.topo >= 0 && e.fim <= h + 1, `${w}px: paleta e tabuleiro juntos na edição: ` + JSON.stringify(e));
      await pg.tap('#sAnalyze');
      check(boards.size === 1, `${w}px: tabuleiro no mesmo lugar em todas as abas: ` + [...boards].join(' | '));
    }
  },
  async jogar(pg) {
    await pg.goto(URL); await pg.tap('#tPlay'); await pg.selectOption('#selDepth', '3');
    check(await text(pg, '#playStatus') === 'Sua vez.', 'estado: ' + await text(pg, '#playStatus'));
    await mv(pg, 'e2', 'e4'); await lunaMoved(pg, 2); await mv(pg, 'g1', 'f3'); await lunaMoved(pg, 4);
    // Nova partida com um toque, e a volta
    const antes = await pg.evaluate(() => __tab.play.sans.join(' '));
    await pg.tap('#bNew'); check(await pg.evaluate(() => __tab.play.sans.length) === 0, 'nova partida');
    await desfazer(pg); check(await pg.evaluate(() => __tab.play.sans.join(' ')) === antes, 'partida de volta');
    // Trocar de lado também tem volta, mesmo com a Luna já jogando a partida nova e outra aba aberta
    await pg.selectOption('#selSide', '-1'); await pg.tap('#tTac'); await desfazer(pg);
    check(await pg.evaluate(() => __tab.mode + __tab.play.side + __tab.play.sans.join(' ')) === 'play1' + antes && await pg.inputValue('#selSide') === '1', 'lado e partida de volta');
    check(await pg.evaluate(() => document.querySelector('#board .coord.f').textContent) === 'a', 'tabuleiro do lado certo');
    // Voltar lance enquanto a Luna pensa: devolve só o seu lance, e a Luna não joga depois
    await pg.selectOption('#selDepth', 'sched'); await mv(pg, 'b1', 'c3');
    await pg.waitForFunction(() => document.getElementById('playStatus').textContent.includes('de até 20 s'));
    check(await pg.evaluate(() => document.getElementById('playStatus').classList.contains('busy')), 'indicador de espera');
    await pg.tap('#bUndo');
    check(await pg.evaluate(() => __tab.play.sans.join(' ')) === antes && await text(pg, '#playStatus') === 'Sua vez.', 'lance devolvido: ' + await text(pg, '#playStatus'));
    await pg.selectOption('#selDepth', '2'); await mv(pg, 'd2', 'd4'); await lunaMoved(pg, 6);
    check((await pg.evaluate(() => __tab.play.sans.join(' '))).startsWith(antes + ' d4'), 'a partida segue com o lance corrigido');
    // Sem nada a perder, nenhum aviso
    await pg.goto('about:blank'); await pg.goto(URL); await pg.evaluate(() => localStorage.clear()); await pg.goto('about:blank'); await pg.goto(URL);
    await pg.tap('#tPlay'); await pg.tap('#bNew'); check(await pg.isHidden('#undoBar'), 'sem aviso numa partida vazia');
  },
  async estudo(pg) {
    await pg.goto(URL); await pg.uncheck('#chkHint');
    // Abre com as regras valendo
    check(await pg.isHidden('#palette') && await text(pg, '#studyStatus') === 'Vez das brancas.', 'Estudo abre sem a paleta');
    await mv(pg, 'd1', 'd8'); check(await pieceAt(pg, 'd8') === 'bQ', 'dama não pula os peões');
    await mv(pg, 'e2', 'e4'); check(await text(pg, '#nLbl') === '1/1' && await text(pg, '#studyStatus') === 'Vez das pretas.', 'lance com regras: ' + await text(pg, '#nLbl'));
    // Edição: moldura, estado, paleta visível junto do tabuleiro e volta passo a passo
    await pg.tap('#sEdit');
    const e = await pg.evaluate(() => { return { ed: document.querySelector('.frame').classList.contains('editing'), nav: !!document.getElementById('nPrev').offsetParent }; });
    check(e.ed && !e.nav && (await text(pg, '#studyStatus')).startsWith('Editando'), 'moldura e estado da edição: ' + JSON.stringify(e));
    check(await pg.isDisabled('#sUndo'), 'nada a desfazer');
    await pg.tap('#palette [data-tool=x]'); await tap(pg, 'a2'); await pg.tap('#sClear');
    check((await text(pg, '#studyStatus')).includes('problemas') && await pg.isDisabled('#sAnalyze'), 'posição inválida não sai da edição');
    await pg.tap('#sUndo'); check(await pieceAt(pg, 'a2') === '' && await pieceAt(pg, 'e1') === 'wK', 'desfaz limpar');
    await pg.tap('#sUndo'); check(await pieceAt(pg, 'a2') === 'wP', 'desfaz apagar');
    await pg.tap('#sAnalyze'); check(await text(pg, '#nLbl') === '1/1' && await pg.isHidden('#undoBar'), 'nada mudou: lances mantidos');
    // Mudou a posição: os lances saem, com volta
    await pg.tap('#sEdit'); await tap(pg, 'a2'); await pg.tap('#sAnalyze');
    check(await text(pg, '#nLbl') === '0/0' && await pieceAt(pg, 'a2') === '', 'nova posição');
    await desfazer(pg); check(await text(pg, '#nLbl') === '1/1' && await pieceAt(pg, 'a2') === 'wP' && await pieceAt(pg, 'e4') === 'wP', 'estudo de volta: ' + await text(pg, '#nLbl'));
    // Apagar os lances, importar por cima e abrir uma tática por cima
    await importar(pg, '1. e4 e5 2. Nf3 Nc6'); await desfazer(pg); check(await text(pg, '#nLbl') === '1/1', 'importação desfeita');
    await pg.tap('#sReset'); check(await text(pg, '#nLbl') === '0/0', 'lances apagados'); await desfazer(pg); check(await text(pg, '#nLbl') === '1/1', 'lances de volta');
    await pg.tap('#tTac'); await pg.tap('#tacToStudy');
    check(await pg.isHidden('#palette') && !(await text(pg, '#studyStatus')).startsWith('Editando'), 'tática abre com as regras');
    await desfazer(pg); check(await text(pg, '#nLbl') === '1/1', 'estudo de volta depois da tática');
    // O texto que não deu para copiar aparece num campo, não na linha de estado
    await pg.evaluate(() => { navigator.clipboard.writeText = () => Promise.reject(new Error('negado')); });
    await pg.tap('#sCopyPgn'); await pg.waitForSelector('#copyOut', { state: 'visible' });
    check((await pg.inputValue('#copyOut')).includes('1. e4') && (await text(pg, '#studyStatus')).length < 80, 'PGN no campo para copiar');
  },
  async sugestaoETaticas(pg) {
    await pg.goto(URL); await importar(pg, '6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1');
    await pg.waitForFunction(() => document.getElementById('hintLine').textContent.includes('Luna sugere Ra8# (mate em 1)'), null, { timeout: 60000 });
    await mv(pg, 'a1', 'a8'); check(await pg.isHidden('#hintLine') && (await text(pg, '#studyStatus')).includes('xeque-mate'), 'sem sugestão depois do mate');
    await pg.tap('#tTac'); check(await pg.isHidden('#hintLine') && await pg.isHidden('#studyStatus'), 'estado do Estudo não vaza para outra aba');
    const cls = () => pg.evaluate(() => document.getElementById('tacStatus').className);
    const u = await pg.evaluate(() => __tab.tac.b.legalMoves().find(m => !m.promo && !__tab.tac.pos.bm.includes(m.uci)).uci);
    await mv(pg, u.slice(0, 2), u.slice(2, 4)); check(await cls() === 'status bad', 'erro em vermelho: ' + await cls());
    await pg.reload(); check(await cls() === 'status bad', 'erro em vermelho depois de recarregar');
    await pg.tap('#tacRetry'); check(await cls() === 'status', 'cor neutra ao tentar de novo');
    const v = await pg.evaluate(() => __tab.tac.pos.bm[0]);
    await mv(pg, v.slice(0, 2), v.slice(2, 4)); if (await pg.isVisible('#promoPick')) await pg.tap(`#promoPick button[data-promo="${v[4]}"]`);
    check(await cls() === 'status ok', 'acerto em verde');
    // Partidas: lance, marca e avaliação na linha de estado
    await pg.tap('#tSf'); check((await text(pg, '#sfStatus')).startsWith('Início da partida'), 'início: ' + await text(pg, '#sfStatus'));
    for (let i = 0; i < 60 && !(await pg.locator('#moveList .nag.b').count()); i++) await pg.selectOption('#selSf', String(i));
    await pg.tap('#moveList .mv:has(.nag.b) >> nth=0');
    check(/^\d+[.…] \S+: erro grave · Stockfish ([+−]\d|mate)/.test(await text(pg, '#sfStatus')), 'erro grave no estado: ' + await text(pg, '#sfStatus'));
  },
};

(async () => {
  const br = await chromium.launch();
  const res = await Promise.allSettled(Object.entries(TESTS).map(async ([nome, f]) => {
    const cx = await br.newContext({ viewport: { width: 412, height: 785 }, isMobile: true, hasTouch: true });
    cx.setDefaultTimeout(15000);
    const pg = await cx.newPage(), errs = []; pg.on('pageerror', e => errs.push(e.message));
    try { await f(pg); check(!errs.length, 'erros na página: ' + errs.join('; ')); } catch (e) { throw new Error(nome + ': ' + e.message + (errs.length ? ' | página: ' + errs.join('; ') : '')); }
  }));
  await br.close();
  const bad = res.filter(r => r.status === 'rejected');
  bad.forEach(r => console.error(r.reason.message));
  if (bad.length) process.exit(1);
  console.log('ok: abas no topo; estado e botões na primeira tela (3 tamanhos); "Desfazer"; "Voltar lance" com a Luna pensando; edição do Estudo; sugestão, táticas e partidas na linha de estado');
})();
