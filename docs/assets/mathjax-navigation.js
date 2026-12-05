// The initial page is typeset by MathJax itself. Re-typeset after instant navigation.
if (typeof document$ !== "undefined") {
  let initialPage = true;
  document$.subscribe(() => {
    if (initialPage) {
      initialPage = false;
      return;
    }

    const mathJax = window.MathJax;
    if (mathJax?.startup?.promise) {
      mathJax.startup.promise = mathJax.startup.promise.then(() => {
        mathJax.typesetClear();
        return mathJax.typesetPromise();
      });
    }
  });
}
