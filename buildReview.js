/**
 * Turn MedPath's plain-text analysis into a clean, sectioned HTML report.
 * Exact logic ported from n8n "Code in JavaScript" node.
 *
 * @param {string} inputText - Raw reasoning output text from the AI model
 * @returns {{ html: string, text: string }}
 */
function buildReview(inputText) {
  let raw = (inputText || '').trim();

  // Strip markdown code fences if present in output
  if (raw.startsWith('```') && raw.endsWith('```')) {
    raw = raw.replace(/^```[a-zA-Z]*\n?/, '').replace(/\n?```$/, '').trim();
  }

  function esc(s) {
    return String(s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');
  }

  // Split the response into its three labelled sections.
  function section(label, next) {
    const start = raw.indexOf(label);

    if (start === -1) {
      return '';
    }

    let from = start + label.length;
    let end = raw.length;

    for (const n of next) {
      const idx = raw.indexOf(n, from);

      if (idx !== -1 && idx < end) {
        end = idx;
      }
    }

    return raw.slice(from, end).trim();
  }

  const hypoBlock = section(
    'TOP_HYPOTHESES:',
    [
      'MISSING_TEST:',
      'RECOMMENDED_NEXT_STEP:'
    ]
  );

  const missingTest = section(
    'MISSING_TEST:',
    [
      'RECOMMENDED_NEXT_STEP:'
    ]
  );

  const nextStep = section(
    'RECOMMENDED_NEXT_STEP:',
    []
  );

  // Parse the numbered hypotheses.
  const hypotheses = [];

  if (hypoBlock) {
    const chunks = hypoBlock.split(
      /\n(?=\s*\d+\.)/
    );

    for (const chunk of chunks) {
      const text = chunk.trim();

      if (!text) {
        continue;
      }

      const evIdx = text.search(
        /Supporting evidence\s*:/i
      );

      let head = text;
      let evidence = '';

      if (evIdx !== -1) {
        head = text
          .slice(0, evIdx)
          .trim();

        evidence = text
          .slice(evIdx)
          .replace(
            /Supporting evidence\s*:/i,
            ''
          )
          .trim();
      }

      head = head
        .replace(/^\s*\d+\.\s*/, '')
        .trim();

      let name = head;
      let likelihood = '';

      const likeMatch = head.match(
        /Likelihood\s*:\s*(High|Medium|Low)/i
      );

      if (likeMatch) {
        likelihood = likeMatch[1];

        name = head
          .slice(0, likeMatch.index)
          .replace(/[—\-–]\s*$/, '')
          .trim();
      }

      hypotheses.push({
        name,
        likelihood,
        evidence
      });
    }
  }

  let resolvedMissingTest = missingTest;
  let resolvedNextStep = nextStep;

  // Fallback JSON parsing if model responded with structured JSON
  if (!hypoBlock && (raw.startsWith('{') || raw.includes('"top_hypotheses"') || raw.includes('"TOP_HYPOTHESES"') || raw.includes('"hypotheses"'))) {
    let parsedJson = null;
    try {
      parsedJson = JSON.parse(raw);
    } catch (_) {
      const match = raw.match(/\{[\s\S]*\}/);
      if (match) {
        try { parsedJson = JSON.parse(match[0]); } catch (__) {}
      }
    }

    if (parsedJson && typeof parsedJson === 'object') {
      const rawHypoList = parsedJson.top_hypotheses || parsedJson.TOP_HYPOTHESES || parsedJson.hypotheses || parsedJson.patterns || [];
      if (Array.isArray(rawHypoList)) {
        for (const item of rawHypoList) {
          if (typeof item === 'string') {
            hypotheses.push({ name: item, likelihood: '', evidence: '' });
          } else if (item && typeof item === 'object') {
            hypotheses.push({
              name: item.name || item.condition || item.pattern || item.title || '',
              likelihood: item.likelihood || '',
              evidence: item.evidence || item.supporting_evidence || ''
            });
          }
        }
      }

      if (!resolvedMissingTest) {
        resolvedMissingTest = parsedJson.missing_test || parsedJson.MISSING_TEST || parsedJson.next_best_test || (Array.isArray(parsedJson.missing_data) ? parsedJson.missing_data.join(', ') : '');
      }

      if (!resolvedNextStep) {
        resolvedNextStep = parsedJson.recommended_next_step || parsedJson.RECOMMENDED_NEXT_STEP || parsedJson.next_step || (Array.isArray(parsedJson.recommendations) ? parsedJson.recommendations.join(', ') : '');
      }
    }
  }

  // Create likelihood badge.
  function badge(level) {
    const l = (level || '').toLowerCase();

    let color = '#6b7280';

    if (l === 'high') {
      color = '#b91c1c';
    } else if (l === 'medium') {
      color = '#b45309';
    } else if (l === 'low') {
      color = '#047857';
    }

    if (!level) {
      return '';
    }

    return (
      '<span style="' +
      'display:inline-block;' +
      'padding:2px 10px;' +
      'border-radius:12px;' +
      'font-size:12px;' +
      'font-weight:600;' +
      'color:#fff;' +
      'background:' + color + ';' +
      'margin-left:8px;">' +
      esc(level) +
      '</span>'
    );
  }

  let hypoHtml = '';

  if (hypotheses.length) {
    for (let i = 0; i < hypotheses.length; i++) {
      const h = hypotheses[i];

      hypoHtml +=
        '<div style="' +
        'margin:0 0 16px 0;' +
        'padding:14px 16px;' +
        'background:#f9fafb;' +
        'border:1px solid #e5e7eb;' +
        'border-radius:8px;">' +
        '<div style="' +
        'font-size:16px;' +
        'font-weight:600;' +
        'color:#111827;">' +
        (i + 1) +
        '. ' +
        esc(h.name) +
        badge(h.likelihood) +
        '</div>' +
        (
          h.evidence
            ? '<div style="' +
              'margin-top:8px;' +
              'font-size:14px;' +
              'color:#374151;' +
              'line-height:1.55;">' +
              '<span style="' +
              'font-weight:600;' +
              'color:#6b7280;">' +
              'Supporting evidence:' +
              '</span> ' +
              esc(h.evidence) +
              '</div>'
            : ''
        ) +
        '</div>';
    }
  } else {
    hypoHtml =
      '<pre style="' +
      'white-space:pre-wrap;' +
      'font-family:inherit;' +
      'font-size:14px;' +
      'color:#374151;">' +
      esc(hypoBlock || raw) +
      '</pre>';
  }

  // Create section cards.
  function card(title, body) {
    return (
      '<div style="margin:0 0 16px 0;">' +
      '<h2 style="' +
      'font-size:13px;' +
      'text-transform:uppercase;' +
      'letter-spacing:0.06em;' +
      'color:#6b7280;' +
      'margin:0 0 10px 0;">' +
      esc(title) +
      '</h2>' +
      body +
      '</div>'
    );
  }

  // Final HTML report.
  const html =
    '<div style="' +
    'max-width:720px;' +
    'margin:0 auto;' +
    'padding:8px 4px;' +
    'font-family:-apple-system,BlinkMacSystemFont,' +
    "'Segoe UI',Roboto,Helvetica,Arial,sans-serif;" +
    'color:#111827;">' +
    '<h1 style="' +
    'font-size:22px;' +
    'margin:0 0 4px 0;">' +
    'MedPath — Clinical Review' +
    '</h1>' +
    '<p style="' +
    'margin:0 0 20px 0;' +
    'font-size:13px;' +
    'color:#9ca3af;">' +
    'Patterns surfaced for a doctor to review — not a diagnosis.' +
    '</p>' +
    card(
      'Top Hypotheses',
      hypoHtml
    ) +
    card(
      'Missing Test',
      '<div style="' +
      'font-size:15px;' +
      'color:#374151;">' +
      esc(
        resolvedMissingTest ||
        'None identified'
      ) +
      '</div>'
    ) +
    card(
      'Recommended Next Step',
      '<div style="' +
      'font-size:15px;' +
      'color:#374151;' +
      'line-height:1.55;">' +
      esc(
        resolvedNextStep ||
        '—'
      ) +
      '</div>'
    ) +
    '</div>';

  return {
    html,
    text: raw
  };
}

module.exports = { buildReview };
