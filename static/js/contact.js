// static/js/contact.js
// Script ini hanya untuk form di contact.html

document
  .getElementById("contact-form")
  .addEventListener("submit", handleContactFormSubmit);

async function handleContactFormSubmit(event) {
  event.preventDefault(); // Mencegah submit form HTML biasa

  const form = event.target;
  const successMessage = document.getElementById("form-success-message");

  // Kumpulkan data form
  const formData = new FormData(form);
  const data = Object.fromEntries(formData.entries());

  try {
    // Kirim data ke endpoint API Flask
    const response = await fetch("/api/contact", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });

    if (!response.ok) {
      throw new Error("Gagal mengirim pesan.");
    }

    // Tampilkan pesan sukses
    successMessage.classList.remove("hidden");
    form.reset(); // Kosongkan form

    // Sembunyikan pesan setelah beberapa detik
    setTimeout(() => {
      successMessage.classList.add("hidden");
    }, 5000);
  } catch (error) {
    console.error("Error form kontak:", error);
    alert("Maaf, terjadi kesalahan saat mengirim pesan.");
  }
}
