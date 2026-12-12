// Keep mockup links clickable without navigating away
document.querySelectorAll('a[href^="#"]').forEach((link) => {
  link.addEventListener("click", (event) => {
    event.preventDefault();
  });
});

// Minimal Save button feedback for the Short Description workflow
const saveBtn = document.getElementById("save-btn");
const saveToast = document.getElementById("save-toast");

if (saveBtn && saveToast) {
  saveBtn.addEventListener("click", () => {
    saveToast.hidden = false;
    setTimeout(() => {
      saveToast.hidden = true;
    }, 2500);
  });
}

// Show sticky top bar only when the main hero title scrolls out of view
const topBar = document.querySelector(".top-bar");
const heroTitle = document.querySelector(".description-title");

if (topBar && heroTitle) {
  const observer = new IntersectionObserver(
    ([entry]) => {
      topBar.classList.toggle("visible", !entry.isIntersecting);
    },
    { threshold: 0 }
  );
  observer.observe(heroTitle);
}
