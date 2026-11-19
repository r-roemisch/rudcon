// Applies the theme the Author picked before the first paint, so the screen does not flash.
// Without a stored choice, the system's light or dark setting applies (see styles.css).
(function () {
  try {
    var theme = localStorage.getItem("rudcon-theme");
    if (theme === "light" || theme === "dark") {
      document.documentElement.dataset.theme = theme;
    }
  } catch (e) {
    // Storage is blocked: follow the system setting.
  }
})();
