"""An invented results page with the same table structure as the real site."""


def row(case, employer, salary, place="AUSTIN, TX", title="DATA SCIENTIST", submitted="05/31/2024"):
    return (f'<tr><td><a href="index.php?em=x">{employer}</a></td><td>{title}</td>'
            f'<td><a href="details.php?id={case}" target="_blank">{salary}</a></td><td>{place}</td>'
            f'<td class="d-sm-none">{submitted}</td><td class="d-sm-none">10/01/2024</td></tr>')


def page(*rows):
    return ('<html><body><table border="1" id="myTable" class="tablesorter">'
            '<thead><tr><th>EMPLOYER</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table></body></html>")
