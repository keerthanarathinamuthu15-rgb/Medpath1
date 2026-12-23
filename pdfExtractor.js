const pdf = require('pdf-parse');

/**
 * Extracts text from a PDF buffer across all pages.
 * Replicates n8n "Extract from File" node with joinPages: true.
 *
 * @param {Buffer} dataBuffer - In-memory PDF buffer from multer
 * @returns {Promise<{ text: string, numpages: number }>}
 */
async function extractPdfText(dataBuffer) {
  if (!dataBuffer || !Buffer.isBuffer(dataBuffer)) {
    const error = new Error('Invalid or missing PDF buffer');
    error.statusCode = 400;
    throw error;
  }

  let data;
  try {
    data = await pdf(Buffer.from(dataBuffer));
  } catch (err) {
    // Retry once with fresh buffer view in case of initial engine worker setup race
    try {
      data = await pdf(Buffer.from(dataBuffer));
    } catch (retryErr) {
      const error = new Error(`Failed to parse PDF document: ${retryErr.message || err.message}`);
      error.statusCode = 400;
      throw error;
    }
  }

  const text = (data.text || '').trim();

  return {
    text,
    numpages: data.numpages || 1
  };
}

module.exports = { extractPdfText };
