from .request import Request
from . import parsers


class Client:
    def __init__(self):
        self.req = Request()
        
    def get_latest_feed(self):
        """Gets the latest updates from NovelUpdates.

        Parameters
        ----------
        None

        Returns
        -------
        :class:`list`
            A dictionary containing the latest novel updates from NovelUpdates.
            Contains all information and links for each update.
        """
        req = self.req.get("https://www.novelupdates.com/")
        return parsers.parseFeed(req)

    def search_series(self, name):
        """Searches for a series by name.

        Uses the NovelUpdates live search endpoint, which returns each match as
        a title, series link and thumbnail. Use series_info for full metadata.

        Parameters
        ----------
        name : :class:`str`
            The name of the series to search for.

        Returns
        -------
        :class:`list`
            A list of dictionaries, one per result, each with the title, link
            and image for the series.
        """
        data = {
            "action": "nd_ajaxsearchmain",
            "strType": "desktop",
            "strOne": name,
            "strSearchType": "series",
        }
        req = self.req.post("https://www.novelupdates.com/wp-admin/admin-ajax.php", data=data)
        return parsers.parseSearch(req)

    def series_info(self, series_id):
        """Gets information about a series.

        Parameters
        ----------
        series_id : :class:`str`
            The slug of the series from its URL (/series/{series_id}).

        Returns
        -------
        :class:`dict`
            A dictionary containing information about the series.
            Contains all information and links for the series.
        """
        req = self.req.get(f"https://www.novelupdates.com/series/{series_id}")
        return parsers.parseSeries(req, extras=False)

    def series_groups(self, series_id):
        """Gets the groups that are translating a series.

        Parameters
        ----------
        series_id : :class:`str`
            The slug of the series from its URL (/series/{series_id}).

        Returns
        -------
        :class:`list`
            A dictionary containing information about the groups.
            Contains all information and links for each group.
        """
        req = self.req.get(f"https://www.novelupdates.com/series/{series_id}")
        extras = parsers.parseSeries(req, extras=True)
        data = {"action": "nd_getgroupnovel", "mygrr": extras["grr_groups"], "mypostid": extras["postid"]}
        req2 = self.req.post("https://www.novelupdates.com/wp-admin/admin-ajax.php", data=data)
        return req2.text