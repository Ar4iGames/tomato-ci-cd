// Прогрессивное улучшение: год выпуска в подвале и доступный возврат наверх.
(() => {
  const links = document.querySelectorAll('a[href="#top"]');
  for (const link of links) {
    link.addEventListener("click", (event) => {
      const target = document.querySelector("#top");
      if (!target) return;
      event.preventDefault();
      target.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }
})();
