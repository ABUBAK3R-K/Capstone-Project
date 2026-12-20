import { animate } from "motion";
import {
  createIcons,
  Download,
  ArrowDownRight,
  ArrowUpRight,
  MapPin,
  Compass,
  BookOpen,
  Route,
  FileText,
  Store,
  Bookmark,
  Map,
  ChevronRight,
  Smartphone,
} from "lucide";
createIcons({
  icons: {
    Download,
    ArrowDownRight,
    ArrowUpRight,
    MapPin,
    Compass,
    BookOpen,
    Route,
    FileText,
    Store,
    Bookmark,
    Map,
    ChevronRight,
    Smartphone,
  },
});
if (
  !matchMedia("(prefers-reduced-motion: reduce)").matches &&
  document.querySelector(".scene")
) {
  animate(
    ".scene",
    { transform: ["translateY(12px)", "translateY(0px)"], opacity: [0.6, 1] },
    { duration: 0.65 },
  );
}
const chooser = document.querySelector("#start");
if (chooser) {
  const routes = await fetch("/stops.json")
    .then((r) => r.json())
    .catch(() => []);
  if (routes.length) {
    for (const route of routes)
      chooser.add(new Option(route.name, String(chooser.length)));
    const render = () => {
      const list = document.querySelector("#suggestions");
      list.replaceChildren(
        ...routes[chooser.selectedIndex].results.map(
          ({ name, category, km }) => {
            const item = document.createElement("li"),
              b = document.createElement("b"),
              small = document.createElement("small");
            b.textContent = name;
            small.textContent = category + " · " + km + " km";
            item.append(b, small);
            return item;
          },
        ),
      );
    };
    chooser.onchange = render;
    render();
    chooser.disabled = false;
  } else
    document.querySelector(".sample").textContent =
      "The example is unavailable. Open the catalogue in the app to explore.";
}
