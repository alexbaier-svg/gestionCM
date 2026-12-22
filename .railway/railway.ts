import { defineRailway, github, project, service } from "railway/iac";
// This repository manages only its own resources in the environment. Other
// repositories export their own partial name.
// See https://docs.railway.com/infrastructure-as-code#multi-repo-projects
export const partial = "web";
export default defineRailway(() => {
  const web = service("web", {
    source: github("alexbaier-svg/gestionCM", { branch: "master", checkSuites: false }),
    build: { buildCommand: "python manage.py collectstatic --noinput", buildEnvironment: "V3", builder: "RAILPACK" },
    start: "gunicorn config.wsgi --log-file -",
    preDeploy: "python manage.py migrate --noinput",
    replicas: { "sfo": 1 },
    domains: ["gestioncm.asisteme.cl"],
  });

  return project("responsible-renewal", {
    variables: { managed: false },
    resources: [web],
  });
});
