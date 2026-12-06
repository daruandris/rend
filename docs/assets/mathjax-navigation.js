window.MathJax = {
  options: { ignoreHtmlClass: ".*|", processHtmlClass: "arithmatex" },
  startup: {
    pageReady() {
      const mathJax = window.MathJax;
      let queue = Promise.resolve();

      function typesetPage() {
        const article = document.querySelector("article");
        queue = queue
          .then(() => {
            if (!article?.isConnected) return;
            mathJax.typesetClear();
            mathJax.texReset();
            return mathJax.typesetPromise([article]);
          })
          .catch(error => console.error("Rend MathJax", error));
      }

      // The navigation stream emits the initial document and subsequent page swaps.
      if (typeof document$ !== "undefined") document$.subscribe(typesetPage);
      else typesetPage();
      return queue;
    },
  },
};
