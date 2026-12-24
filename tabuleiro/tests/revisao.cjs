// Teste de navegador da etapa 3 da avaliação de design e UX de 2026-12-24: a peça volta depois do erro, dica,
// explicação da tática, revisão espaçada (3, 7 e 21 dias) e "melhor era X" com os botões de erro em Partidas.
// Uso: node tabuleiro/tests/revisao.cjs  (precisa do pacote "playwright" com Chromium instalado)
const path = require('path');
const { chromium } = require('playwright');

const URL = 'file://' + path.resolve(__dirname, '..', 'tabuleiro.html');
const DIA = 864e5, HOJE = new Date('2026-12-24T12:00:00').getTime();
const sq = t => 'abcdefgh'.indexOf(t[0]) + 8 * (+t[1] - 1);
function check(cond, msg) { if (!cond) throw new Error('FALHOU: ' + msg); }
const text = (pg, s) => pg.evaluate(x => document.querySelector(x).textContent.trim(), s);
const jogar = async (pg, u) => {
  await pg.tap(`#board .sq[data-sq="${sq(u.slice(0, 2))}"]`); await pg.tap(`#board .sq[data-sq="${sq(u.slice(2, 4))}"]`);
  if (await pg.isVisible('#promoPick')) await pg.tap(`#promoPick button[data-promo="${u[4] || 'q'}"]`);
};
const certo = pg => pg.evaluate(() => __tab.tac.pos.bm[0]);
const errado = pg => pg.evaluate(() => __tab.tac.b.legalMoves().find(m => !m.promo && ![...__tab.tac.pos.bm, ...(__tab.tac.pos.ok || [])].includes(m.uci)).uci);
const id = pg => pg.evaluate(() => __tab.tac.pos && __tab.tac.pos.id);
const fila = pg => pg.evaluate(() => (JSON.parse(localStorage.getItem(__tab.REV_KEY)) || { items: {} }).items);
const daqui = (pg, dias) => pg.clock.setFixedTime(HOJE + dias * DIA);
// Leva o baralho atual até a primeira posição que passa no filtro
const achar = async (pg, deck, filtro) => {
  await pg.selectOption('#selDeck', deck);
  for (let i = 0; i < 800 && !(await pg.evaluate(f => new Function('p', 'return ' + f)(__tab.tac.pos), filtro)); i++) await pg.evaluate(() => document.getElementById('tacNext').click());
  check(await pg.evaluate(f => new Function('p', 'return ' + f)(__tab.tac.pos), filtro), 'posição com ' + filtro);
};

const TESTS = {
  async erroEExplicacao(pg) {
    await pg.goto(URL); await pg.tap('#tTac'); await achar(pg, 'lichess', 'p.temas.includes("fork") && p.temas.includes("mate") === false');
    check(!/fork|garfo/i.test(await text(pg, '#pTac')), 'o tema não aparece antes da resposta');
    const fen = await pg.evaluate(() => __tab.tac.pos.fen);
    // Tudo no mesmo instante da página, para o teste não depender da pressa da máquina
    const ruim = await errado(pg);
    const noTabuleiro = await pg.evaluate(([de, para]) => {
      for (const s of [de, para]) document.querySelector(`#board .sq[data-sq="${s}"]`).click();
      return __tab.tac.b.stack.length;
    }, [sq(ruim.slice(0, 2)), sq(ruim.slice(2, 4))]);
    check(noTabuleiro === 1 && await pg.isHidden('#tacWhy'), 'o lance errado aparece por um instante');
    await pg.waitForFunction(f => __tab.tac.b.fen() === f && __tab.tac.state === 'solve', fen);
    check((await text(pg, '#tacStatus')).includes('Tente de novo') && await pg.isHidden('#tacWhy'), 'o aviso fica, sem entregar a solução');
    // Quem joga antes de a peça voltar não perde o toque
    await jogar(pg, await errado(pg)); await jogar(pg, await certo(pg));
    check((await text(pg, '#tacStatus')).startsWith('Certo'), 'acerto logo depois do erro: ' + await text(pg, '#tacStatus'));
    await pg.waitForTimeout(1000); check(await pg.evaluate(() => __tab.tac.state) === 'ok', 'o relógio do erro não apaga o acerto');
    const why = await text(pg, '#tacWhy');
    check(why.includes('Garfo: uma peça ataca') && why.includes('volta para você em 3 dias'), 'explicação: ' + why);
    check((await text(pg, '#tacScore')).includes('0 de 1'), 'só a primeira resposta conta: ' + await text(pg, '#tacScore'));
    // A linha inteira no tabuleiro
    const line = await pg.evaluate(() => __tab.tac.pos.line);
    check(await pg.locator('#tacWhy [data-ply]').count() === line.length + 1, 'um botão por lance');
    await pg.tap(`#tacWhy [data-ply="${line.length}"]`);
    check(await pg.evaluate(() => __tab.tac.b.stack.map(u => u.m.uci).join()) === line.join(), 'fim da linha no tabuleiro');
    await pg.keyboard.press('ArrowLeft'); check(await pg.evaluate(() => __tab.tac.b.stack.length) === line.length - 1, 'seta do teclado volta um lance');
    await pg.reload(); check(await pg.evaluate(() => __tab.tac.b.stack.length) === line.length - 1 && await pg.isVisible('#tacWhy'), 'explicação retomada');
    await pg.tap('#tacWhy [data-ply="0"]'); check(await pg.evaluate(() => __tab.tac.b.fen()) === fen, 'posição inicial');
  },
  async lancesQuaseIguais(pg) {
    await pg.goto(URL); await pg.tap('#tTac'); await achar(pg, 'luna', 'p.ok && p.jogou');
    check(/^Certo: \S+ vale quase o mesmo que \S+\.$/.test((await jogar(pg, await pg.evaluate(() => __tab.tac.pos.ok[0])), await text(pg, '#tacStatus'))), 'alternativa aceita: ' + await text(pg, '#tacStatus'));
    const why = await text(pg, '#tacWhy');
    check(/Avaliação do Stockfish para as (brancas|pretas): .+ o lance da Luna: /.test(why) && why.includes('Quase igual'), 'explicação do erro da Luna: ' + why);
    check(Object.keys(await fila(pg)).length === 0 && (await text(pg, '#tacScore')).includes('1 de 1'), 'acerto não entra na revisão');
    // Repetir o erro da Luna tem aviso próprio
    await pg.tap('#tacNext');
    const u = await pg.evaluate(() => { const b = __tab.tac.b, s = __tab.tac.pos.jogou.san; return b.legalMoves().find(m => b.san(m) === s).uci; });
    await jogar(pg, u); check((await text(pg, '#tacStatus')).includes('foi o que a Luna jogou'), 'mesmo erro da Luna: ' + await text(pg, '#tacStatus'));
  },
  async revisao(pg) {
    await pg.clock.setFixedTime(HOJE);
    await pg.goto(URL); await pg.tap('#tTac');
    await pg.selectOption('#selDeck', 'rever'); check((await text(pg, '#tacStatus')).startsWith('Nada para rever'), 'lista vazia: ' + await text(pg, '#tacStatus'));
    check(await pg.isDisabled('#tacNext') && await pg.isDisabled('#tacSolve'), 'sem posição, sem ações');
    // Erro, dica e "Ver solução" entram na lista
    await pg.selectOption('#selDeck', 'wac'); const a = await id(pg); await jogar(pg, await errado(pg));
    await pg.tap('#tacNext'); const b = await id(pg); await pg.tap('#tacHint');
    check((await text(pg, '#tacStatus')).startsWith('Dica') && await pg.evaluate(() => { const t = __tab.tac, u = t.pos.bm[0]; return t.sel === 'abcdefgh'.indexOf(u[0]) + 8 * (+u[1] - 1); }), 'a dica marca a peça');
    await pg.tap('#tacNext'); const c = await id(pg); await pg.tap('#tacSolve'); check((await text(pg, '#tacStatus')).startsWith('Solução') && await pg.isVisible('#tacWhy'), 'ver solução explica');
    check(Object.keys(await fila(pg)).sort().join() === [a, b, c].sort().join(), 'fila: ' + JSON.stringify(await fila(pg)));
    check(await pg.isHidden('#tacDue'), 'nada para hoje');
    await pg.selectOption('#selDeck', 'rever'); check((await text(pg, '#tacStatus')).includes('em 3 dias'), 'quando volta: ' + await text(pg, '#tacStatus'));
    await pg.selectOption('#selDeck', 'wac');
    // Três dias depois: um convite, e as três voltam
    await daqui(pg, 2); await pg.reload(); check(await pg.isHidden('#tacDue'), 'dois dias depois ainda não');
    await daqui(pg, 3); await pg.reload(); check((await text(pg, '#tacReview')) === 'Rever 3 posições que você errou', 'convite: ' + await text(pg, '#tacReview'));
    await pg.tap('#tacReview');
    const vistas = [];
    for (let i = 0; i < 2; i++) { vistas.push(await id(pg)); await jogar(pg, await certo(pg)); check((await text(pg, '#tacWhy')).includes('Acertou na revisão: volta em 7 dias'), 'próximo intervalo'); await pg.tap('#tacNext'); }
    await pg.reload(); vistas.push(await id(pg)); check(vistas.sort().join() === [a, b, c].sort().join(), 'a revisão continua depois de recarregar: ' + vistas);
    const x = await id(pg); await jogar(pg, await errado(pg)); await pg.tap('#tacNext');
    check((await text(pg, '#tacStatus')).startsWith('Nada para rever hoje'), 'fim da revisão: ' + await text(pg, '#tacStatus'));
    // Quem errou volta ao começo; quem acertou três vezes sai
    await daqui(pg, 6); await pg.reload(); await pg.tap('#tacNext').catch(() => {}); check(await id(pg) === x, 'a errada volta em 3 dias: ' + await id(pg));
    await jogar(pg, await certo(pg)); await daqui(pg, 13); await pg.selectOption('#selDeck', 'wac'); await pg.selectOption('#selDeck', 'rever');
    for (let i = 0; i < 3; i++) { await jogar(pg, await certo(pg)); await pg.tap('#tacNext'); }
    await daqui(pg, 34); await pg.selectOption('#selDeck', 'wac'); await pg.selectOption('#selDeck', 'rever');
    for (let i = 0; i < 3; i++) { await jogar(pg, await certo(pg)); check((await text(pg, '#tacWhy')).includes('saiu da lista'), 'sai na terceira'); if (i < 2) await pg.tap('#tacNext'); }
    check(Object.keys(await fila(pg)).length === 0, 'lista vazia no fim');
    check((await text(pg, '#tacScore')).includes('0 de 3'), 'a revisão não mexe no placar: ' + await text(pg, '#tacScore'));
    // Lista estragada não derruba a página
    await pg.evaluate(() => localStorage.setItem(__tab.REV_KEY, '{"v":1,"items":{"WAC.001":3,"nada":[0,1],"WAC.002":[9,1],"WAC.003":[0,1]}}'));
    await pg.reload(); await pg.selectOption('#selDeck', 'rever'); check(await id(pg) === 'WAC.003', 'só a entrada boa vale: ' + await id(pg));
  },
  async dados(pg) {
    await pg.goto(URL);
    const r = await pg.evaluate(() => {
      const { TAC, THEMES, THEMES_PLAIN } = __tab, all = Object.values(TAC).flat();
      return { semLinha: all.filter(p => !p.line || p.line[0] !== p.bm[0] || p.line.length % 2 === 0).map(p => p.id), ids: new Set(all.map(p => p.id)).size === all.length,
        semNome: [...new Set(TAC.lichess.flatMap(p => p.temas))].filter(t => !THEMES[t] && !THEMES_PLAIN.has(t)) };
    });
    check(!r.semLinha.length && r.ids && !r.semNome.length, 'baralhos: ' + JSON.stringify(r));
    // Toda posição mostra a explicação sem erro
    await pg.tap('#tTac');
    for (const deck of ['luna', 'lichess', 'wac']) {
      await pg.selectOption('#selDeck', deck);
      const ruins = await pg.evaluate(() => { const out = []; for (let i = __tab.tac.order.length; i--;) { document.getElementById('tacSolve').click(); const t = document.getElementById('tacWhy').textContent; if (t.length < 60 || /undefined|NaN/.test(t)) out.push([__tab.tac.pos.id, t]); document.getElementById('tacNext').click(); } return out.slice(0, 5); });
      check(!ruins.length, deck + ': ' + JSON.stringify(ruins));
    }
  },
  async partidas(pg) {
    await pg.goto(URL); await pg.tap('#tSf');
    for (let i = 0; i < 60 && await pg.locator('#moveList .nag.m, #moveList .nag.b').count() < 2; i++) await pg.selectOption('#selSf', String(i));
    const n = await pg.locator('#moveList .nag.m, #moveList .nag.b').count();
    check(await text(pg, '#eLbl') === `${n} erros` && await pg.isDisabled('#ePrev'), 'contagem: ' + await text(pg, '#eLbl'));
    for (let i = 1; i <= n; i++) {
      await pg.tap('#eNext');
      check(await text(pg, '#eLbl') === `${i} de ${n}` && /: erro( grave)?\. Melhor era \S+ · Stockfish/.test(await text(pg, '#sfStatus')), 'erro ' + i + ': ' + await text(pg, '#sfStatus'));
      check((await pg.innerHTML('#arrow')).includes('#d55e00'), 'seta laranja no erro');
    }
    check(await pg.isDisabled('#eNext'), 'último erro'); await pg.tap('#ePrev'); check(await text(pg, '#eLbl') === `${n - 1} de ${n}`, 'volta um erro');
    await pg.tap('#bPrev'); check((await pg.innerHTML('#arrow')).includes('#15781b'), 'seta verde antes do erro');
    await pg.tap('#tTac'); check(await pg.isHidden('#errCtl'), 'botões de erro só em Partidas');
  },
};

(async () => {
  const br = await chromium.launch();
  const res = await Promise.allSettled(Object.entries(TESTS).map(async ([nome, f]) => {
    const ctx = await br.newContext({ viewport: { width: 412, height: 785 }, hasTouch: true, isMobile: true }), pg = await ctx.newPage(), errs = [];
    pg.on('pageerror', e => errs.push(e.message)); pg.setDefaultTimeout(20000);
    try { await f(pg); check(!errs.length, 'erros na página: ' + errs.join('; ')); } catch (e) { throw new Error(nome + ': ' + e.message); } finally { await ctx.close(); }
  }));
  await br.close();
  const ruins = res.filter(r => r.status === 'rejected');
  ruins.forEach(r => console.error(r.reason.message));
  if (ruins.length) process.exit(1);
  console.log('ok: revisão (erro e volta da peça, dica, explicação, lances quase iguais, 3/7/21 dias, dados, erros em Partidas)');
})();
