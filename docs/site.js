{
  // The drawing at the top: the first time with an AI, then the same steps without it.
  const stage = document.getElementById("stage");
  const buttons = [...stage.querySelectorAll("button")];
  const play = (replay) => {
    stage.classList.toggle("replay", replay);
    buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(replay === (i === 1))));
    stage.classList.remove("play");
    void stage.offsetWidth; // starts the animation again
    stage.classList.add("play");
  };
  buttons.forEach((b, i) => b.addEventListener("click", () => play(i === 1)));

  // The main button goes to the visitor's own system.
  const agent = navigator.userAgent;
  const phone = /Android|iPhone|iPad/.test(agent) || (/Mac/.test(agent) && navigator.maxTouchPoints > 1);
  const system = phone ? "" : /Windows/.test(agent) ? "Windows" : /Mac/.test(agent) ? "Mac" : /Linux/.test(agent) ? "Linux" : "";
  const main = document.getElementById("main-download");
  if (system) {
    main.textContent = main.dataset.for.replace("*", system);
    main.href = "#" + system.toLowerCase();
  }

  // Each download button opens the release page, unless GitHub gives the address of the file itself.
  fetch("https://api.github.com/repos/h1dr0gene/freefall-in-blood/releases/tags/preview")
    .then((r) => (r.ok ? r.json() : { assets: [] }))
    .then(({ assets }) => {
      for (const a of document.querySelectorAll("a[data-app]")) {
        // The app's name may change: the newest file that ends with the system is the app.
        const ends = new RegExp(`^(?!evidence|SHA).*-${a.dataset.app}\\.(zip|tar\\.gz)$`);
        const [file] = assets.filter((f) => ends.test(f.name)).sort((x, y) => y.created_at.localeCompare(x.created_at));
        if (file) a.href = file.browser_download_url;
      }
    })
    .catch(() => {});
}
