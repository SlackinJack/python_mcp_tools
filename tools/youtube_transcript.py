# from modules.config import get_config
from modules.server import mcp


import youtube_transcript_api as api


@mcp.tool()
def youtube_transcript(video_id, language_code="en"):
    """Retrieves the transcript of a YouTube video (or from YouTube-based video solutions, like Invidious instances).
    Return and phrase the result back to the user in a natural way.

    Say the result of the webpage back to the user in a clear, natural way.
    If the fetch fails, explain the error to the user where appropriate.
    In the event that a webpage does not load with this tool, do not extrapolate what is assumed to be the contents of the site.

    Args:
        video_id: The video ID of the video (the video ID is after watch?v=<video_id>, so with https://youtube.com/watch?v=abCd1_234, it is "abCd1_234").
        language_code: The language of the transcript to fetch. This will be 2 letters in length (e.g, "en", "fr", "ru", etc.).

    Returns:
        A str of the video's captions, or an error message.
    """

    try:
        srt = api.YouTubeTranscriptApi().fetch(video_id, languages=[language_code], preserve_formatting=True)
        captions = ""
        if srt.is_generated:
            pass
        for s in srt.snippets:
            if s.text is not None:
                captions += s.text + " "
        captions = captions.replace("\xa0", "")
        return captions
    except Exception as e:
        return str(e)
