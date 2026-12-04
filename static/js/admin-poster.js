document.addEventListener('DOMContentLoaded', () => {
  const input = document.getElementById('id_imagen');
  const preview = document.getElementById('poster-preview');
  const feedback = document.getElementById('poster-feedback');
  if (!input || !preview || !feedback) return;
  let temporaryUrl;
  input.addEventListener('change', () => {
    if (temporaryUrl) URL.revokeObjectURL(temporaryUrl);
    const file = input.files[0];
    if (!file) return;
    temporaryUrl = URL.createObjectURL(file);
    preview.onload = () => {
      feedback.textContent = `${preview.naturalWidth} × ${preview.naturalHeight} px · ${(file.size / 1024 / 1024).toFixed(1)} MB. Recomendado: 600 × 900 px, proporción 2:3.`;
    };
    preview.onerror = () => { feedback.textContent = 'No se puede previsualizar esta imagen. Selecciona JPG, PNG o WebP.'; };
    preview.src = temporaryUrl;
  });
});
