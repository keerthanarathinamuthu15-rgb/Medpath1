const OpenAI = require('openai');

const SYSTEM_PROMPT = `You are MedPath, a clinical reasoning assistant supporting a doctor.

Analyze ONLY the information contained in the patient record.

Identify up to 2 possible clinical conditions or clinical patterns suggested by the documented information.

For each pattern, provide only facts explicitly present in the record as supporting evidence.

Identify exactly ONE important missing test or investigation based on the documented findings.

Recommend exactly ONE appropriate next step for clinical review.

Do not invent patient information.
Do not assume unmentioned symptoms, tests, medications, history, or examination findings.
Do not provide a definitive diagnosis.
Patterns are for doctor review and are not a diagnosis.

Respond ONLY in this format:

TOP_HYPOTHESES:
1. [Condition or clinical pattern] — Likelihood: [High/Medium/Low]
   Supporting evidence: [specific facts explicitly present in the record]
2. [Condition or clinical pattern] — Likelihood: [High/Medium/Low]
   Supporting evidence: [specific facts explicitly present in the record]

MISSING_TEST: [one specific missing test/investigation, or "None identified"]

RECOMMENDED_NEXT_STEP: [one concise sentence for clinical review]`;

/**
 * Executes MedPath reasoning chain using OpenAI Chat Completions API.
 * Replicates n8n "MedPath Reasoning" LangChain LLM chain node.
 *
 * @param {string} patientRecordText - Extracted text from patient PDF record
 * @returns {Promise<string>} - Model completion text
 */
async function generatePatientReview(patientRecordText) {
  const apiKey = process.env.OPENAI_API_KEY;
  if (!apiKey) {
    const error = new Error('OPENAI_API_KEY is not configured on the server');
    error.statusCode = 500;
    throw error;
  }

  const model = process.env.OPENAI_MODEL || 'gpt-5-mini';
  const openai = new OpenAI({ apiKey });

  const response = await openai.chat.completions.create({
    model,
    messages: [
      {
        role: 'system',
        content: SYSTEM_PROMPT
      },
      {
        role: 'user',
        content: `Patient medical record:\n${patientRecordText}`
      }
    ]
  });

  const completionText = response.choices?.[0]?.message?.content || '';
  if (!completionText.trim()) {
    const error = new Error('OpenAI model returned an empty response');
    error.statusCode = 502;
    throw error;
  }

  return completionText;
}

module.exports = {
  generatePatientReview,
  SYSTEM_PROMPT
};
