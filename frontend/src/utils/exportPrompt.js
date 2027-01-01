function slugify(text) {
  const slug = (text || '')
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 40);
  return slug || 'prompt';
}

/**
 * Download the current prompt as a portable JSON file.
 */
export function exportPrompt({ systemPrompt, userPrompt, model, response }) {
  const payload = {
    version: 1,
    exported_at: new Date().toISOString(),
    system_prompt: systemPrompt,
    user_prompt: userPrompt,
    model: model,
    response: response || '',
  };

  const blob = new Blob([JSON.stringify(payload, null, 2)], {
    type: 'application/json',
  });
  const url = URL.createObjectURL(blob);

  const link = document.createElement('a');
  link.href = url;
  link.download = `sharpie-${slugify(userPrompt)}.json`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);

  URL.revokeObjectURL(url);
}
