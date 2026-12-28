// Teste de navegador da etapa 4 da avaliação de design e UX de 2026-12-24: arrastar e animar as peças, faixa de fim de
// partida, lances em português, importação de PGN, textos recolhidos e tamanho dos controles.
// Uso: node tabuleiro/tests/acabamento.cjs  (precisa do pacote "playwright" com Chromium instalado)
const path = require('path');
const { chromium } = require('playwright');

const URL = 'file://' + path.resolve(__dirname, '..', 'tabuleiro.html');
const sq = t => 'abcdefgh'.indexOf(t[0]) + 8 * (+t[1] - 1);
function check(cond, msg) { if (!cond) throw new Error('FALHOU: ' + msg); }
const text = (pg, s) => pg.evaluate(x => document.querySelector(x).textContent.trim(), s);
const pieceAt = (pg, t) => pg.evaluate(s => { const e = document.querySelector(`#board .sq[data-sq="${s}"] .pc`); return e ? e.className.replace('pc ', '') : ''; }, sq(t));
const tap = (pg, t) => pg.tap(`#board .sq[data-sq="${sq(t)}"]`);
const centro = async (pg, t) => { const b = await pg.locator(`#board .sq[data-sq="${sq(t)}"]`).boundingBox(); return { x: b.x + b.width / 2, y: b.y + b.height / 2 }; };
const importar = async (pg, t) => { await pg.evaluate(() => { document.getElementById('importBox').open = true; }); await pg.fill('#sImport', t); await pg.tap('#sLoad'); };
// Arrasta com o dedo (eventos de toque de verdade, pelo protocolo do navegador)
const dedo = async (pg, a, b, noMeio) => {
  const cdp = await pg.context().newCDPSession(pg), p = await centro(pg, a), q = await centro(pg, b), ev = (type, pt) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: pt ? [pt] : [] });
  await ev('touchStart', p); for (let i = 1; i <= 5; i++) await ev('touchMove', { x: p.x + (q.x - p.x) * i / 5, y: p.y + (q.y - p.y) * i / 5 });
  if (noMeio) await noMeio(); await ev('touchEnd');
};
const mouse = async (pg, a, b) => { const p = await centro(pg, a), q = await centro(pg, b); await pg.mouse.move(p.x, p.y); await pg.mouse.down(); await pg.mouse.move(q.x, q.y, { steps: 5 }); await pg.mouse.up(); };
const lances = pg => pg.evaluate(() => [...document.querySelectorAll('#studyMoves .mv')].map(e => e.textContent).join(' '));

const TESTS = {
  async arrastar(pg) {
    await pg.goto(URL); await pg.uncheck('#chkHint'); await pg.evaluate(() => window.scrollTo(0, 0));
    const y0 = await pg.evaluate(() => scrollY);
    await dedo(pg, 'e2', 'e4', async () => {
      const m = await pg.evaluate(([de, para]) => { const q = s => document.querySelector(`[data-sq="${s}"]`); return { solta: q(de).classList.contains('dragging') && q(de).querySelector('.pc').style.transform !== '', alvo: q(para).classList.contains('over'), destinos: document.querySelectorAll('.tgt').length }; }, [sq('e2'), sq('e4')]);
      check(m.solta && m.alvo && m.destinos === 2, 'a peça segue o dedo: ' + JSON.stringify(m));
    });
    check(await pieceAt(pg, 'e4') === 'wP' && await lances(pg) === 'e4' && await pg.evaluate(() => scrollY) === y0, 'arrastar com o dedo joga e não rola a página: ' + await lances(pg));
    await mouse(pg, 'e7', 'e5'); check(await lances(pg) === 'e4 e5', 'arrastar com o mouse: ' + await lances(pg));
    // Soltar onde não pode devolve a peça e deixa a seleção; os dois toques seguem valendo
    await dedo(pg, 'g1', 'g5'); check(await pieceAt(pg, 'g1') === 'wN' && await lances(pg) === 'e4 e5' && !(await pg.locator('.dragging, .over').count()), 'casa impossível: a peça volta');
    await tap(pg, 'f3'); check(await lances(pg) === 'e4 e5 Cf3', 'toque depois de arrastar: ' + await lances(pg));
    // Rolar a página por uma casa vazia (d5) continua possível; a peça da vez (g8) prende o dedo
    check(await pg.evaluate(() => getComputedStyle(document.querySelector('[data-sq="35"]')).touchAction !== 'none' && getComputedStyle(document.querySelector('[data-sq="62"]')).touchAction === 'none'), 'só as peças da vez prendem o dedo');
    // Edição: qualquer casa serve
    await pg.tap('#sEdit'); await dedo(pg, 'a1', 'd5'); check(await pieceAt(pg, 'd5') === 'wR' && await pieceAt(pg, 'a1') === '', 'arrastar na edição');
    // Promoção ao soltar
    await pg.goto(URL); await importar(pg, '8/P6k/8/8/8/8/8/K7 w - - 0 1'); await dedo(pg, 'a7', 'a8'); await pg.tap('#promoPick [data-promo="r"]');
    check(await lances(pg) === 'a8=T', 'promoção arrastando: ' + await lances(pg));
    await pg.tap('#sReset'); await pg.evaluate(() => window.scrollTo(0, 0)); await mouse(pg, 'a7', 'a8'); check(await pg.isVisible('#promoPick'), 'soltar o mouse não fecha o seletor de promoção');
    await pg.click('#promoPick [data-promo="n"]'); check(await lances(pg) === 'a8=C', 'promoção com o mouse: ' + await lances(pg));
  },
  async animacao(pg) {
    await pg.goto(URL); await pg.uncheck('#chkHint');
    const anda = () => pg.evaluate(() => document.getElementById('board').getAnimations({ subtree: true }).length);
    const clica = (...ss) => pg.evaluate(l => { for (const s of l) document.querySelector(`#board [data-sq="${s}"]`).click(); return document.getElementById('board').getAnimations({ subtree: true }).length; }, ss.map(sq));
    check(await clica('e2', 'e4') === 1, 'o lance desliza'); await pg.waitForTimeout(400);
    check(await anda() === 0 && !(await pg.locator('.moving').count()), 'a animação termina');
    await importar(pg, '1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. O-O Nf6 5. d3 d6');
    check(await pg.evaluate(() => { document.getElementById('nEnd').click(); return document.getElementById('board').getAnimations({ subtree: true }).length; }) === 0, 'salto não anima');
    await pg.evaluate(() => document.querySelectorAll('#studyMoves .mv')[5].click());
    check(await pg.evaluate(() => { document.getElementById('nNext').click(); return document.getElementById('board').getAnimations({ subtree: true }).length; }) === 2, 'no roque andam as duas peças');
    // Em Jogar, a página redesenha logo depois do lance, porque a Luna começa a pensar: a peça continua deslizando
    await pg.tap('#tPlay'); check(await clica('d2', 'd4') === 1, 'o redesenho não corta a animação');
    await pg.emulateMedia({ reducedMotion: 'reduce' }); await pg.tap('#tStudy'); await pg.waitForTimeout(300); await pg.tap('#nStart'); check(await clica('a2', 'a3') === 0, 'sem animação quando o aparelho pede menos movimento');
  },
  async fimDePartida(pg) {
    await pg.goto(URL); await pg.tap('#tPlay'); await pg.selectOption('#selSide', '0');
    check(await pg.isDisabled('#bResign'), 'sem lances, não há do que desistir');
    for (const [a, b] of [['f2', 'f3'], ['e7', 'e5'], ['g2', 'g4'], ['d8', 'h4']]) { await tap(pg, a); await tap(pg, b); }
    check(await pg.isVisible('#endBanner') && (await text(pg, '#endBanner')).startsWith('Xeque-mate!'), 'faixa de mate');
    const f = await pg.evaluate(() => { const q = document.getElementById('endBanner').getBoundingClientRect(), b = document.getElementById('board').getBoundingClientRect(), rei = document.querySelector('[data-sq="4"]').getBoundingClientRect(); return { alt: q.height / b.height, livre: q.bottom <= rei.top || q.top >= rei.bottom }; });
    check(f.alt < .2 && f.livre, 'a faixa é baixa e não cobre o rei: ' + JSON.stringify(f));
    await pg.waitForSelector('#endBanner', { state: 'hidden', timeout: 5000 });
    check((await text(pg, '#playStatus')).includes('venceram por xeque-mate'), 'o resultado fica na linha de estado');
    await pg.tap('#bFlip'); await pg.tap('#bFlip'); check(await pg.isHidden('#endBanner'), 'não volta a cada redesenho');
    await pg.tap('#bNew'); await pg.tap('#undoGo').catch(() => {}); await pg.tap('#bUndo'); await pg.tap('#bResign'); await pg.tap('#bResign');
    check((await text(pg, '#endBanner')).startsWith('Desistência'), 'faixa de desistência'); await pg.tap('#endBanner'); check(await pg.isHidden('#endBanner'), 'some ao toque');
    // Contra a Luna: de pretas, o lance dela sozinho não abre a desistência
    await pg.selectOption('#selDepth', '2'); await pg.selectOption('#selSide', '-1'); await pg.waitForFunction(() => __tab.play.sans.length === 1 && !__tab.play.thinking);
    check(await pg.isDisabled('#bResign'), 'só o lance da Luna não conta');
    await tap(pg, 'e7'); await tap(pg, 'e5'); await pg.waitForFunction(() => __tab.play.sans.length === 3); check(await pg.isEnabled('#bResign'), 'depois do seu lance, conta');
    check((await pg.evaluate(() => document.getElementById('lunaTime').textContent)).includes('profundidade 2,'), 'profundidade do último lance: ' + await pg.evaluate(() => document.getElementById('lunaTime').textContent));
    // Peça sem lances
    await tap(pg, 'a8'); check(await text(pg, '#playStatus') === 'Esta torre não tem lances agora.', 'peça presa: ' + await text(pg, '#playStatus'));
  },
  async portugues(pg) {
    await pg.goto(URL); await pg.uncheck('#chkHint');
    const lido = await pg.evaluate(() => {
      const { Board, parseTyped } = __tab, INI = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';
      const l = (fen, t) => { const m = parseTyped(new Board(fen), t); return m ? m.uci : null; };
      const ROQUE = '4k3/8/8/3p4/4P3/8/8/R3K2R w KQ - 0 1', PROM = '5rk1/6P1/8/8/8/8/8/K7 w - - 0 1', EP = '4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2', DUAS = '4k3/8/8/8/8/8/8/R3K1NR w - - 0 1', CC = '4k3/8/8/8/8/5N2/8/1N2K3 w - - 0 1';
      return [[INI, 'Cf3', 'g1f3'], [INI, 'Nf3', 'g1f3'], [INI, 'cf3', 'g1f3'], [INI, 'Cgf3', 'g1f3'], [INI, 'Cg1-f3', 'g1f3'], [INI, 'g1f3', 'g1f3'], [INI, 'e4', 'e2e4'], [INI, 'E4', null], [INI, 'Cf4', null], [INI, 'Rd2', null], [INI, 'abacaxi', null],
        [ROQUE, 'o-o', 'e1g1'], [ROQUE, '0-0-0', 'e1c1'], [ROQUE, 'exd5', 'e4d5'], [ROQUE, 'e4:d5', 'e4d5'], [ROQUE, 'd5', null], [ROQUE, 'Re2', 'e1e2'], [ROQUE, 'Th7', 'h1h7'], [ROQUE, 'Rh7', 'h1h7'],
        [PROM, 'gxf8=D+', 'g7f8q'], [PROM, 'gxf8Q', 'g7f8q'], [PROM, 'gxf8c', 'g7f8n'], [PROM, 'gxf8', null], [EP, 'exd6 e.p.', 'e5d6'], [EP, 'exd6ep', 'e5d6'], [DUAS, 'Th5', 'h1h5'], [CC, 'Cd2', null], [CC, 'Cbd2', 'b1d2']]
        .map(([f, t, quer]) => [t, quer, l(f, t)]).filter(x => x[1] !== x[2]);
    });
    check(!lido.length, 'lances escritos [texto, esperado, lido]: ' + JSON.stringify(lido));
    // PGN em português, em inglês e ambíguo (só torre ou rei) dão a mesma partida
    const EN = '1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O', PT = '1. e4 e5 2. Cf3 Cc6 3. Bb5 a6 4. Ba4 Cf6 5. O-O';
    await importar(pg, EN); check(await text(pg, '#botPlayer') === 'Brancas', 'PGN sem nomes: ' + await text(pg, '#botPlayer'));
    for (const t of [EN, PT]) { await importar(pg, t); check(await lances(pg) === 'e4 e5 Cf3 Cc6 Bb5 a6 Ba4 Cf6 O-O', 'lista em português: ' + await lances(pg)); }
    await importar(pg, '1. a4 h5 2. Ra3 Rh6'); check(await lances(pg) === 'a4 h5 Ta3 Th6', 'R de torre: ' + await lances(pg));
    await importar(pg, '1. e4 e5 2. Re2 Re7'); check(await lances(pg) === 'e4 e5 Re2 Re7', 'R de rei: ' + await lances(pg));
    // Nomes e resultado vão e voltam, com as letras do PGN; um outro lance tira o resultado
    await pg.evaluate(() => { window.copiado = ''; navigator.clipboard.writeText = t => { window.copiado = t; return Promise.resolve(); }; });
    const copia = async () => { await pg.tap('#sCopyPgn'); return pg.evaluate(() => window.copiado); };
    await importar(pg, '[Event "x"]\n[White "Ana <b>"]\n[Black "Beto"]\n\n1. e4 e5 2. Cf3 ½-½\n\n[Event "y"]\n[White "Outra"]\n\n1. d4 d5 1-0');
    check((await text(pg, '#importStatus')).includes('3 meios-lances') && (await text(pg, '#importStatus')).includes('mais de uma partida'), 'duas partidas: ' + await text(pg, '#importStatus'));
    check((await text(pg, '#botPlayer')) === 'Ana <b> brancas', 'nome no tabuleiro: ' + await text(pg, '#botPlayer'));
    let c = await copia(); check(c.includes('[White "Ana <b>"]') && c.includes('[Black "Beto"]') && c.includes('[Result "1/2-1/2"]') && c.includes('2. Nf3 1/2-1/2'), 'PGN copiado: ' + c);
    await pg.reload(); check((await text(pg, '#botPlayer')) === 'Ana <b> brancas', 'nome depois de recarregar');
    await pg.evaluate(() => { navigator.clipboard.writeText = t => { window.copiado = t; return Promise.resolve(); }; });
    await tap(pg, 'd2'); await tap(pg, 'd4'); c = await copia(); check(c.includes('[Result "*"]') && c.includes('Beto'), 'variante sem o resultado: ' + c);
    // Erros dizem o que houve
    await importar(pg, 'https://lichess.org/abcdefgh'); check((await text(pg, '#importStatus')).includes('link') && await pg.evaluate(() => document.getElementById('importStatus').classList.contains('bad')), 'link avisado');
    await pg.fill('#studySan', 'Dh8'); await pg.tap('#studySanGo'); check(await text(pg, '#studyStatus') === 'Dh8 não é possível aqui.', 'ilegal: ' + await text(pg, '#studyStatus'));
    await pg.fill('#studySan', 'oi?'); await pg.tap('#studySanGo'); check((await text(pg, '#studyStatus')).startsWith('Não entendi'), 'sem sentido: ' + await text(pg, '#studyStatus'));
    // Tripla repetição no meio da linha não trava o Estudo
    await importar(pg, '1. Nf3 Nf6 2. Ng1 Ng8 3. Nf3 Nf6 4. Ng1 Ng8 5. e4 e5 6. d4'); await pg.evaluate(() => document.querySelectorAll('#studyMoves .mv')[7].click());
    check(await text(pg, '#studyStatus') === 'Vez das brancas.', 'a linha continua: ' + await text(pg, '#studyStatus'));
    await tap(pg, 'd2'); await tap(pg, 'd4'); check((await lances(pg)).endsWith('Cg8 d4'), 'outro lance depois da repetição: ' + await lances(pg));
    // Partidas: lista e estado em português
    await pg.tap('#tSf'); check(!/[NQK]/.test(await pg.evaluate(() => [...document.querySelectorAll('#moveList .mv')].map(e => e.textContent).join(' '))), 'lista de Partidas sem letras do inglês');
  },
  async tela(pg) {
    await pg.goto(URL);
    check(await pg.isHidden('#genes') && /v\d+, (rating|ainda sem rating medido \(v\d+:) \d+ ± \d+/.test(await text(pg, '#about summary')), 'Sobre a Luna recolhido: ' + await text(pg, '#about summary'));
    await pg.tap('#about summary'); check(await pg.isVisible('#genes') && await pg.locator('#genes .grp').count() === 4, 'genes em 4 grupos');
    const letra = await pg.evaluate(() => { const t = document.querySelector('#chart text'); return 11 * t.ownerSVGElement.getBoundingClientRect().width / t.ownerSVGElement.viewBox.baseVal.width; }); check(letra >= 10, 'letra do gráfico: ' + letra);
    for (const t of ['tStudy', 'tPlay', 'tSf', 'tTac']) {
      await pg.tap('#' + t);
      const ruins = await pg.evaluate(() => [...document.querySelectorAll('.wrap button, .wrap select, .wrap input.sanIn, .wrap input[type=checkbox] + label')].filter(e => e.offsetParent && !e.closest('.lineMoves')).map(e => [e.id || e.textContent, Math.round(e.getBoundingClientRect().height)]).filter(x => x[1] < 44));
      check(!ruins.length, t + ', controles com menos de 44 px: ' + JSON.stringify(ruins));
      check(await pg.evaluate(() => document.documentElement.scrollWidth <= innerWidth), t + ': sem rolagem para o lado');
      check(!(await pg.locator('details.more[open]').count()), t + ': texto técnico recolhido');
    }
    await pg.tap('#tStudy'); check(await pg.isHidden('#studyMoves') && await pg.evaluate(() => document.getElementById('evalBar').style.visibility === 'visible'), 'lista vazia escondida e barra no lugar');
    // Contraste das coordenadas (WCAG 1.4.3) e pontos redondos no gráfico
    const cor = await pg.evaluate(() => { const L = c => { const [r, g, b] = c.match(/[\d.]+/g).slice(0, 3).map(v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * r + .7152 * g + .0722 * b; }; return [...document.querySelectorAll('.coord')].map(e => { const [a, b] = [L(getComputedStyle(e).color), L(getComputedStyle(e.parentNode).backgroundColor)].sort((x, y) => y - x); return (a + .05) / (b + .05); }); });
    check(cor.length === 16 && Math.min(...cor) >= 4.5, 'contraste das coordenadas: ' + Math.min(...cor));
    await pg.tap('#tSf'); for (let i = 0; i < 60 && !(await pg.locator('#evalChart i').count()); i++) await pg.selectOption('#selSf', String(i));
    const pt = await pg.locator('#evalChart i').first().boundingBox(); check(Math.abs(pt.width - 8) < .1 && Math.abs(pt.height - 8) < .1, 'ponto do gráfico: ' + JSON.stringify(pt));
    // "Próxima" traz o tabuleiro inteiro de volta
    await pg.tap('#tTac'); await pg.tap('#tacSolve'); await pg.evaluate(() => window.scrollTo(0, 250)); await pg.tap('#tacNext');
    check(await pg.evaluate(() => document.getElementById('board').getBoundingClientRect().top) >= 0, 'tabuleiro inteiro depois de "Próxima"');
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
  console.log('ok: arrastar (dedo e mouse), animação, faixa de fim, lances em português, PGN, textos recolhidos, tamanhos e contraste');
})();
