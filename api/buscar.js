export default async function handler(req, res) {
  if (req.method !== 'POST') {
    return res.status(405).json({ error: 'Use POST' });
  }

  const { pergunta, estado = 'TODOS' } = req.body || {};
  if (!pergunta) {
    return res.status(400).json({ error: 'Pergunta é obrigatória' });
  }

  const apiKey = process.env.GEMINI_API_KEY;
  if (!apiKey) {
    return res.status(500).json({ error: 'GEMINI_API_KEY não configurada' });
  }

  try {
    // Lê o normas.json mais recente do próprio site
    const baseUrl = `https://${req.headers.host}`;
    const dataResp = await fetch(`${baseUrl}/normas.json`);
    const data = await dataResp.json();

    let lista = data.normas || [];
    if (estado && estado !== 'TODOS') {
      lista = lista.filter((n) => n.estado === estado);
    }

    // Filtra rapidamente os candidatos mais prováveis antes de enviar à IA
    const termos = pergunta
      .toLowerCase()
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .split(/\s+/)
      .filter((t) => t.length > 2);

    const pontuados = lista
      .map((item) => {
        const texto = `${item.codigo} ${item.descricao} ${item.categoria}`
          .toLowerCase()
          .normalize('NFD')
          .replace(/[\u0300-\u036f]/g, '');
        const score = termos.reduce((acc, t) => acc + (texto.includes(t) ? 1 : 0), 0);
        return { item, score };
      })
      .filter((x) => x.score > 0)
      .sort((a, b) => b.score - a.score)
      .slice(0, 25)
      .map((x) => x.item);

    const candidatos = pontuados.length > 0 ? pontuados : lista.slice(0, 25);

    const prompt = `Você é um assistente especialista em normas técnicas da Enel.
Pergunta do colaborador: "${pergunta}"

Documentos candidatos (sempre com link oficial da Enel):
${JSON.stringify(candidatos, null, 2)}

Responda em português de forma clara, direta e útil, indicando os documentos mais relevantes com código, estado, data de revisão e o link oficial para download. Não invente links.`;

    const geminiResp = await fetch(
      `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key=${apiKey}`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          contents: [{ parts: [{ text: prompt }] }],
        }),
      }
    );

    const geminiJson = await geminiResp.json();
    const resposta =
      geminiJson?.candidates?.[0]?.content?.parts?.[0]?.text ||
      'Não foi possível gerar uma resposta agora.';

    return res.status(200).json({
      resposta,
      atualizado_em: data.atualizado_em,
      documentos: candidatos.slice(0, 8),
    });
  } catch (err) {
    return res.status(500).json({ error: 'Erro interno', detalhe: err.message });
  }
}
