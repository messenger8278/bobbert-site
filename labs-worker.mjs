export default {
  fetch(request, env) {
    const url = new URL(request.url);

    if (/^\/landscape-reports\/admin\/?$/.test(url.pathname)) {
      url.pathname = "/landscape-reports/admin/index.html";
      return env.ASSETS.fetch(new Request(url, request));
    }

    if (/^\/landscape-reports(?:\/\d{4}-\d{2}-\d{2}(?:-[a-z][a-z0-9-]*)?)?\/?$/.test(url.pathname)) {
      url.pathname = url.pathname.replace(/\/$/, "") + "/index.html";
      return env.ASSETS.fetch(new Request(url, request));
    }

    return env.ASSETS.fetch(request);
  },
};
