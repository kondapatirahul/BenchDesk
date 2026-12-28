from datetime import datetime, timezone, date, timedelta


def fold(line):
    """Keep each UTF-8 content line within 75 octets."""
    chunks = []
    current = ""
    for char in line:
        if len((current + char).encode()) > 75:
            chunks.append(current)
            current = " "
        current += char
    return "\r\n".join(chunks + [current])


def escape(value):
    return (
        value.replace("\\", "\\\\")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\n", "\\n")
        .replace(",", "\\,")
        .replace(";", "\\;")
    )


def calendar(rows):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//BenchDesk//Returns//EN"]
    for row in rows:
        day = date.fromisoformat(row["due"])
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:loan-{row['id']}@benchdesk.local",
                "DTSTAMP:" + stamp,
                "DTSTART;VALUE=DATE:" + day.strftime("%Y%m%d"),
                "DTEND;VALUE=DATE:" + (day + timedelta(days=1)).strftime("%Y%m%d"),
                "SUMMARY:Return "
                + escape(row["title"])
                + " ("
                + escape(row["tag"])
                + ")",
                "END:VEVENT",
            ]
        )
    return "\r\n".join(map(fold, lines + ["END:VCALENDAR"])) + "\r\n"
