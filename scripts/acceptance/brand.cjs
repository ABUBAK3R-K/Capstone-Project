const { Resvg } = require("@resvg/resvg-js"),
  fs = require("fs");
fs.mkdirSync("mobile/assets", { recursive: true });
const svg = fs.readFileSync("website/mark.svg", "utf8");
function render(name, source, width) {
  fs.writeFileSync(
    "mobile/assets/" + name + ".png",
    new Resvg(source, { fitTo: { mode: "width", value: width } })
      .render()
      .asPng(),
  );
}
render("cityguide", svg.replace('rx="26"', 'rx="0"'), 1024);
render(
  "foreground",
  svg.replace("0 0 100 100", "-23 -23 146 146").replace(/<rect[^>]+>/, ""),
  1024,
);
render("coast", fs.readFileSync("website/coast.svg", "utf8"), 1200);
