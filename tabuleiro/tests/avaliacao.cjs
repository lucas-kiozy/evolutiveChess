// Teste de navegador da avaliação do Estudo pelo Stockfish (pedido do Lucas em 2026-12-29).
// A partida é a que ele mandou (lichess.org/IPl5UFRm): a barra da Luna dava 8,2 às pretas depois de
// 28...Bxg4 (o Stockfish 16 dá cerca de 1,8) e 1,0 na posição final, que é empate por xeque perpétuo.
// Uso: node tabuleiro/tests/avaliacao.cjs  (precisa do pacote "playwright" com Chromium instalado)
const path = require('path');
const { chromium } = require('playwright');

const URL = 'file://' + path.resolve(__dirname, '..', 'tabuleiro.html');
const PGN = `1. e4 c6 2. d4 d5 3. Nc3 dxe4 4. Nxe4 Nd7 5. Ng5 Ngf6 6. N1f3 h6 7. Nxf7 Kxf7 8. Ne5+ Nxe5 9. dxe5 Qa5+
10. c3 Qxe5+ 11. Be3 e6 12. Bc4 Qe4 13. Qe2 Qxg2 14. O-O-O b5 15. Rhg1 Qxh2 16. Qc2 g5 17. Bd3 Nd5 18. Bg6+ Kf6
19. Qe4 Qc7 20. f4 Nxe3 21. fxg5+ hxg5 22. Qxe3 Bh6 23. Qd4+ e5 24. Qc5 g4+ 25. Kb1 Bf8 26. Qe3 Kxg6 27. Qe4+ Kg7
28. Rxg4+ Bxg4 29. Qxg4+ Kf6 30. Rf1+ Ke7 31. Qg5+ Ke8 32. Qg6+ Kd7 33. Qf5+ Kd6 34. Qf6+ Kc5 35. Qf2+ Kd5
36. Qg2+ e4 37. Rd1+ Ke6 38. Qg6+ Ke7 39. Qxe4+ Kf7 40. Rf1+ Kg8 41. Qg4+ 1-0`;
const falhas = [];
const check = (cond, msg) => { if (!cond) falhas.push(msg); };

const abrir = async (br, antes) => {
  const pg = await br.newPage({ viewport: { width: 390, height: 844 } });
  pg.erros = []; pg.on('pageerror', e => pg.erros.push(e.message));
  if (antes) await pg.addInitScript(antes);
  await pg.goto(URL); await pg.click('#tStudy');
  if (!(await pg.isChecked('#chkHint'))) await pg.check('#chkHint');
  return pg;
};
const importar = async (pg, txt) => {
  await pg.evaluate(() => { document.getElementById('importBox').open = true; });
  await pg.fill('#sImport', txt); await pg.click('#sLoad');
};
const irPara = (pg, n) => pg.evaluate(v => { const s = document.getElementById('nSlider'); s.value = v; (s.oninput || s.onchange)({ target: s }); }, n);
const barra = pg => pg.evaluate(() => { const b = document.getElementById('evalBar'), t = b.getAttribute('aria-label'), m = /([+−])(\d+\.\d+)/.exec(t); return { t, cp: m ? (m[1] === '−' ? -1 : 1) * +m[2] : null }; });
// Espera a conferência acabar: a linha mostra a nota do lance da Luna
const pronto = pg => pg.waitForFunction(() => /Luna sugere .*\((mate|[+−])/.test(document.getElementById('hintLine').textContent), null, { timeout: 90000 });
const linha = pg => pg.textContent('#hintLine');

const casos = {
  // Depois de 28...Bxg4: a vantagem das pretas é pequena, não 8,2
  async exagero(br) {
    const pg = await abrir(br); await importar(pg, PGN); await irPara(pg, 56); await pronto(pg);
    const b = await barra(pg);
    check(b.cp !== null && b.cp < -0.8 && b.cp > -4, 'depois de 28...Bxg4: ' + b.t);
    // Voltar a uma posição já avaliada não pensa de novo
    await irPara(pg, 55); await irPara(pg, 56);
    check((await barra(pg)).t === b.t && (await linha(pg)).includes('Luna sugere'), 'posição já avaliada reaparece na hora');
    check(!pg.erros.length, 'erros: ' + pg.erros.join('; '));
  },
  // 27...Rg7, sugerido pela Luna, entrega a vantagem: a linha avisa e aparecem duas setas
  async erroDaLuna(br) {
    const pg = await abrir(br); await importar(pg, PGN); await irPara(pg, 53); await pronto(pg);
    const l = await linha(pg), setas = await pg.evaluate(() => document.querySelectorAll('#arrow line').length);
    check((await barra(pg)).cp < -5, 'antes de 27...Rg7: ' + (await barra(pg)).t);
    if (l.includes('Luna sugere Rg7')) check(/erro/.test(l) && /Melhor: R|Melhor: B/.test(l) && setas === 2, 'aviso do erro: ' + l + ' setas ' + setas);
    else check(setas === (l.includes('Melhor') ? 2 : 1), 'setas: ' + l + ' ' + setas);
    await pg.click('#tPlay');
    check(await pg.isHidden('#hintLine'), 'sugestão some fora do Estudo');
    check(!pg.erros.length, 'erros: ' + pg.erros.join('; '));
  },
  // Posição final: xeque perpétuo é 0,0
  async empate(br) {
    const pg = await abrir(br); await importar(pg, PGN); await irPara(pg, 81); await pronto(pg);
    const b = await barra(pg);
    check(b.cp !== null && Math.abs(b.cp) < 0.05, 'posição final empatada: ' + b.t);
    // Sinal do lado certo depois de mudar de posição no meio da busca: 80 é mate das brancas
    await irPara(pg, 72); await irPara(pg, 80); await pronto(pg);
    check(/brancas dão mate/.test((await barra(pg)).t), 'mate das brancas em 80: ' + (await barra(pg)).t);
    check(!pg.erros.length, 'erros: ' + pg.erros.join('; '));
  },
  // Sem WebAssembly, a barra volta a ser a da Luna e nada trava
  async semWasm(br) {
    const pg = await abrir(br, () => { delete window.WebAssembly; const W = window.Worker; window.Worker = class extends W { constructor(u) { super(u); this.addEventListener('message', () => {}); } postMessage(m) { if (m === 'uci') throw new Error('sem wasm'); super.postMessage(m); } }; });
    await importar(pg, '6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1'); await pronto(pg);
    check((await barra(pg)).t === 'Vantagem: brancas dão mate em 1' && (await linha(pg)).includes('Luna sugere Ta8# (mate em 1)'), 'sem wasm: ' + (await barra(pg)).t + ' / ' + await linha(pg));
    check((await pg.textContent('#hintBox')).includes('O Stockfish não abriu'), 'aviso de que a barra é a da Luna');
    check(!pg.erros.length, 'erros: ' + pg.erros.join('; '));
  },
};

(async () => {
  const br = await chromium.launch();
  const quais = process.argv.slice(2).length ? process.argv.slice(2) : Object.keys(casos);
  await Promise.all(quais.map(n => casos[n](br).catch(e => falhas.push(n + ': ' + e.message))));
  await br.close();
  if (falhas.length) { console.error('FALHOU:\n- ' + falhas.join('\n- ')); process.exit(1); }
  console.log('ok: ' + quais.join(', '));
})();
