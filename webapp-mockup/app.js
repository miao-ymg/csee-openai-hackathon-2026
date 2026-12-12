// Keep mockup links clickable without navigating away
document.querySelectorAll('a[href^="#"]').forEach((link) => {
  link.addEventListener("click", (event) => {
    event.preventDefault();
  });
});

const saveBtn = document.getElementById("save-btn");
const saveToast = document.getElementById("save-toast");
const shortDescription = document.getElementById("short-description");

if (saveBtn && saveToast && shortDescription) {
  const storageKey = "sam-catalog:WH05:short-description";
  let toastTimer;
  try {
    const saved = localStorage.getItem(storageKey);
    if (saved !== null) {
      shortDescription.defaultValue = saved;
      shortDescription.value = saved;
    }
  } catch {
    // The sample can still be viewed when browser storage is unavailable.
  }
  saveBtn.addEventListener("click", () => {
    try {
      localStorage.setItem(storageKey, shortDescription.value);
      shortDescription.defaultValue = shortDescription.value;
      saveToast.textContent = "Product changes saved.";
    } catch {
      saveToast.textContent = "Product changes could not be saved.";
    }
    clearTimeout(toastTimer);
    saveToast.hidden = false;
    toastTimer = setTimeout(() => {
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
