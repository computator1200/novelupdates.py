from bs4 import BeautifulSoup as bs
import re


def _text(node, default=""):
    """Return stripped text for a node, or a default when the node is missing."""
    return node.get_text(strip=True) if node is not None else default


def _attr(node, name, default=None):
    """Return an attribute for a node, or a default when the node is missing."""
    return node.get(name, default) if node is not None else default


def parseFeed(req):
    soup = bs(req.text, "html.parser")
    feed = []
    for table in soup.find_all("table", id="myTable", class_="tablesorter"):
        tbody = table.find("tbody")
        if tbody is None:
            continue
        for entry in tbody.find_all("tr"):
            cells = entry.select("td")
            if len(cells) < 3:
                continue
            title_a = cells[0].find("a")
            release_a = cells[1].find("a")
            group_a = cells[2].find("a")
            release_href = _attr(release_a, "href", "")
            feed.append({
                "title": _attr(title_a, "title"),
                "nuLink": _attr(title_a, "href"),
                "group": {
                    "name": _attr(group_a, "title"),
                    "link": _attr(group_a, "href"),
                },
                "release": {
                    "name": _attr(release_a, "title"),
                    "link": f"https:{release_href}" if release_href else None,
                },
            })
    return feed


def parseSearch(req):
    """Parse the live search response.

    NovelUpdates serves search through its admin-ajax live search endpoint, which
    returns a compact list of results (title, series link, thumbnail). The older
    full text search page is no longer reachable, so richer per result metadata
    is available through series_info rather than here.
    """
    soup = bs(req.text, "html.parser")
    results = []
    for item in soup.find_all("li", class_="search_li_results"):
        link_node = item.find("a", class_="a_search")
        if link_node is None:
            continue
        img = link_node.find("img")
        image = _attr(img, "src")
        if image:
            if image.startswith("//"):
                image = f"https:{image}"
            if "noimage" in image:
                image = None
        title = _text(link_node)
        link = _attr(link_node, "href")
        if title and link:
            results.append({
                "title": title,
                "link": link,
                "image": image,
            })
    return results


def parseSeries(req, extras=False):
    soup = bs(req.text, "html.parser")

    # The group listing for series_groups is loaded through a second ajax call
    # that needs two tokens embedded on the page.
    if extras:
        grr = soup.find(id="grr_groups")
        postid = soup.find(id="mypostid")
        return {
            "grr_groups": _attr(grr, "value"),
            "postid": _attr(postid, "value"),
        }

    title = _text(soup.find("div", class_="seriestitlenu"))

    image_node = soup.find("div", class_="seriesimg")
    image = _attr(image_node.find("img"), "src") if image_node else None

    type = None
    type_raw = soup.find("div", id="showtype")
    if type_raw is not None:
        type_a = type_raw.find("a")
        type_span = type_raw.find("span")
        name = " ".join(p for p in [_text(type_a), _text(type_span)] if p)
        type = {"name": name, "link": _attr(type_a, "href")}

    def _links(div_id, with_description=False):
        out = []
        container = soup.find("div", id=div_id)
        if container is None:
            return out
        for a in container.find_all("a"):
            entry = {"name": _text(a), "link": _attr(a, "href")}
            if with_description:
                entry["description"] = _attr(a, "title")
            out.append(entry)
        return out

    genre = _links("seriesgenre", with_description=True)
    tags = _links("showtags", with_description=True)
    authors = _links("showauthors")
    artists = _links("showartists")

    rating = []
    ratings_block = soup.find_all("h5", class_="seriesother")
    if len(ratings_block) > 3:
        overall_span = ratings_block[3].find("span")
        if overall_span is not None:
            rating.append({
                "name": "Overall",
                "rating": re.sub(r"[()]", "", _text(overall_span)),
            })
    myrates = soup.find("table", id="myrates")
    if myrates is not None and myrates.find("tbody") is not None:
        score = 5
        for row in myrates.find("tbody").find_all("tr"):
            cells = row.select("td")
            if len(cells) > 1:
                rating.append({"name": score, "rating": _text(cells[1])})
            score -= 1

    language = None
    lang_node = soup.find("div", id="showlang")
    if lang_node is not None:
        lang_a = lang_node.find("a")
        language = {"name": _text(lang_a), "link": _attr(lang_a, "href")}

    year = _text(soup.find("div", id="edityear"))

    status_raw = soup.find("div", id="editstatus")
    if status_raw is not None:
        for br in status_raw.find_all("br"):
            br.replace_with("\n")
    status = _text(status_raw)

    licensed = _text(soup.find("div", id="showlicensed"))
    completely_translated = _text(soup.find("div", id="showtranslated"))

    def _publisher(div_id):
        node = soup.find("div", id=div_id)
        if node is None:
            return None
        a = node.find("a")
        if a is None:
            return None
        return {"name": _text(a), "link": _attr(a, "href")}

    original_publisher = _publisher("showopublisher")
    english_publisher = _publisher("showepublisher")

    release_freq = None
    if len(ratings_block) > 13 and ratings_block[13].next_sibling is not None:
        release_freq = str(ratings_block[13].next_sibling).strip()

    description = ""
    description_raw = soup.find("div", id="editdescription")
    if description_raw is not None:
        for br in description_raw.find_all("br"):
            br.replace_with("\n")
        description = description_raw.get_text().strip()

    associated_names = []
    associated_raw = soup.find("div", id="editassociated")
    if associated_raw is not None:
        associated_names = [
            part.strip()
            for part in associated_raw.get_text("\n").split("\n")
            if part.strip()
        ]

    groups = None
    group_table = soup.find("ol", class_="sp_grouptable")
    if group_table is not None:
        groups = []
        for g in group_table.find_all("li"):
            name_node = g.find("span", style="padding-left:20px;")
            name = _attr(name_node, "title")
            if not name:
                continue
            slug = re.sub(r"[^\w\s]", "", name.replace(" ", "-").lower())
            groups.append({
                "name": name,
                "link": f"https://www.novelupdates.com/group/{slug}",
            })

    latest_chapters = None
    chapters_table = soup.find("table", id="myTable")
    if chapters_table is not None and chapters_table.find("tbody") is not None:
        latest_chapters = []
        for rel in chapters_table.find("tbody").find_all("tr"):
            cells = rel.select("td")
            if len(cells) < 3:
                continue
            group_a = cells[1].find("a")
            release_a = cells[2].find("a")
            latest_chapters.append({
                "date": re.sub(r"\s+", "", _text(cells[0])),
                "group": {
                    "name": _text(group_a),
                    "link": _attr(group_a, "href"),
                },
                "release": {
                    "name": _attr(release_a, "title") or _text(release_a),
                    "link": _attr(release_a, "href"),
                },
            })

    return {
        "title": title,
        "image": image,
        "type": type,
        "genre": genre,
        "tags": tags,
        "rating": rating,
        "language": language,
        "authors": authors,
        "artists": artists,
        "year": year,
        "status": status,
        "licensed": licensed,
        "completely_translated": completely_translated,
        "original_publisher": original_publisher,
        "english_publisher": english_publisher,
        "release_freq": release_freq,
        "description": description,
        "associated_names": associated_names,
        "latest_chapters": latest_chapters,
    }
