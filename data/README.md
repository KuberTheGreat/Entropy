# Downtown Berkeley road subset

[© OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The derived database in berkeley.osm is distributed under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Attribution applies to the map data and resulting map views. The project code license does not replace these terms.

This is a filtered snapshot from the [OSM map API](https://api.openstreetmap.org/api/0.6/map?bbox=-122.272,37.868,-122.267,37.872). Ways crossing the box extend beyond its bounds. To prepare a new source, save a small complete OSM XML response locally and run the following from the repository root.

```sh
.venv/bin/python scripts/extract_osm.py outputs/source.osm data/new.osm
shasum -a 256 data/new.osm
```

Copy configs/berkeley.yaml and change osm.file and osm.sha256 to match. Use trusted local sources. The filter retains selected motor roads, lane, direction and speed tags, road names, junction types and traffic signals. It discards contributor metadata, buildings, pedestrian infrastructure, relations including turn restrictions, and other road classes. Use for simulation research only. Source hash pinning allows exact reuse of the included database without a network request.
