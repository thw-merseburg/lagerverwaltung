from __future__ import annotations

import sqlite3
import shutil
from datetime import date, datetime
from pathlib import Path
from typing import Optional

import streamlit as st


# ---------------------------------------------------------------------------
# THW Lagerverwaltung – Streamlit-Prototyp 0.2
# Lokaler Funktionsprototyp mit SQLite. Nicht für den Produktivbetrieb gedacht.
# ---------------------------------------------------------------------------

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "prototype_data"
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "lagerverwaltung_v02.sqlite3"

DATA_DIR.mkdir(exist_ok=True)
UPLOAD_DIR.mkdir(exist_ok=True)

st.set_page_config(
    page_title="THW Lagerverwaltung · Prototyp 0.2",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      .block-container {padding-top: 1.5rem; padding-bottom: 2rem;}
      [data-testid="stMetric"] {
        border: 1px solid rgba(128,128,128,.25);
        border-radius: 10px;
        padding: 12px 14px;
      }
      div[data-testid="stForm"] {
        border: 1px solid rgba(128,128,128,.22);
        border-radius: 10px;
        padding: 1rem;
      }
      .small-muted {color: #888; font-size: .85rem;}
    </style>
    """,
    unsafe_allow_html=True,
)


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH, timeout=15)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def init_db() -> None:
    with connect() as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                article_number TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                category_id INTEGER NOT NULL REFERENCES categories(id),
                manufacturer TEXT,
                model TEXT,
                manufacturer_article_number TEXT,
                description TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS locations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                parent_id INTEGER REFERENCES locations(id),
                qr_code_id TEXT UNIQUE,
                active INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS inventory_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                inventory_number TEXT NOT NULL UNIQUE,
                article_id INTEGER NOT NULL REFERENCES articles(id),
                location_id INTEGER REFERENCES locations(id),
                serial_number TEXT,
                condition TEXT NOT NULL DEFAULT 'Gut',
                status TEXT NOT NULL DEFAULT 'Verfügbar',
                acquisition_date TEXT,
                acquisition_price REAL,
                notes TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS movements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                inventory_item_id INTEGER NOT NULL REFERENCES inventory_items(id),
                movement_type TEXT NOT NULL,
                from_location_id INTEGER REFERENCES locations(id),
                to_location_id INTEGER REFERENCES locations(id),
                recipient_name TEXT,
                notes TEXT,
                timestamp TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_name TEXT NOT NULL,
                stored_path TEXT NOT NULL,
                mime_type TEXT,
                document_type TEXT NOT NULL,
                external_number TEXT,
                document_date TEXT,
                article_id INTEGER REFERENCES articles(id),
                inventory_item_id INTEGER REFERENCES inventory_items(id),
                notes TEXT,
                uploaded_at TEXT NOT NULL
            );
            """
        )


def seed_demo_data() -> None:
    """Optionales Beispieldatenpaket; wird nur bei leerer Datenbank angelegt."""
    with connect() as con:
        if con.execute("SELECT COUNT(*) FROM categories").fetchone()[0] > 0:
            return

        categories = [
            ("AGG", "Aggregate"),
            ("WZG", "Werkzeuge"),
            ("AUS", "Ausstattung"),
            ("ELT", "Elektrotechnik"),
        ]
        con.executemany("INSERT INTO categories(code, name) VALUES (?, ?)", categories)

        locations = [
            ("SM", "Schirrmeisterei", None, "LOC-SM"),
            ("SM-R03", "Regal 03", 1, "LOC-SM-R03"),
            ("SM-R03-01", "Fachboden 01", 2, "LOC-SM-R03-01"),
            ("FH", "Fahrzeughalle", None, "LOC-FH"),
            ("GS", "Gefahrstofflager", None, "LOC-GS"),
        ]
        con.executemany(
            "INSERT INTO locations(code, name, parent_id, qr_code_id) VALUES (?, ?, ?, ?)",
            locations,
        )

        con.execute(
            """INSERT INTO articles
               (article_number, name, category_id, manufacturer, model, description, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            ("WZG-001", "Akkuschrauber", 2, "Bosch", "GSR 18V-55",
             "Beispielartikel für den Prototyp.", datetime.now().isoformat(timespec="seconds")),
        )
        con.execute(
            """INSERT INTO articles
               (article_number, name, category_id, manufacturer, model, description, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            ("AGG-001", "Stromerzeuger 8 kVA", 1, "Beispielhersteller", "8 kVA",
             "Beispielartikel für den Prototyp.", datetime.now().isoformat(timespec="seconds")),
        )
        con.execute(
            """INSERT INTO inventory_items
               (inventory_number, article_id, location_id, condition, status, notes, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            ("WZG-001-001", 1, 3, "Gut", "Verfügbar", "Beispieldatensatz", datetime.now().isoformat(timespec="seconds")),
        )
        con.execute(
            """INSERT INTO inventory_items
               (inventory_number, article_id, location_id, condition, status, notes, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            ("AGG-001-001", 2, 4, "Gut", "Verfügbar", "Beispieldatensatz", datetime.now().isoformat(timespec="seconds")),
        )


def rows(query: str, params: tuple = ()) -> list[sqlite3.Row]:
    with connect() as con:
        return con.execute(query, params).fetchall()


def execute(query: str, params: tuple = ()) -> None:
    with connect() as con:
        con.execute(query, params)


def get_article_options() -> list[sqlite3.Row]:
    return rows(
        """SELECT a.id, a.article_number, a.name, c.name AS category
           FROM articles a JOIN categories c ON c.id = a.category_id
           ORDER BY a.article_number"""
    )


def get_location_options() -> list[sqlite3.Row]:
    return rows("SELECT id, code, name FROM locations WHERE active = 1 ORDER BY code")


def inventory_query() -> str:
    return """
        SELECT i.id, i.inventory_number, i.serial_number, i.condition, i.status,
               i.acquisition_date, i.acquisition_price, i.notes,
               a.article_number, a.name AS article_name, c.name AS category,
               l.code AS location_code, l.name AS location_name
        FROM inventory_items i
        JOIN articles a ON a.id = i.article_id
        JOIN categories c ON c.id = a.category_id
        LEFT JOIN locations l ON l.id = i.location_id
    """


def label_for_location(loc: sqlite3.Row) -> str:
    return f"{loc['code']} · {loc['name']}"


def label_for_article(article: sqlite3.Row) -> str:
    return f"{article['article_number']} · {article['name']}"


init_db()

# ---------------------------------------------------------------------------
# Sidebar / Navigation
# ---------------------------------------------------------------------------

with st.sidebar:
    st.title("THW Lagerverwaltung")
    st.caption("OV Merseburg · Prototyp 0.2")
    page = st.radio(
        "Navigation",
        ["Dashboard", "Artikel", "Inventar", "Lagerorte", "Bewegungen", "Dokumente"],
        label_visibility="collapsed",
    )
    st.divider()
    st.caption("Lokaler Prototyp · SQLite")
    if st.button("Beispieldaten anlegen", use_container_width=True):
        seed_demo_data()
        st.success("Beispieldaten wurden angelegt, sofern die Datenbank leer war.")
        st.rerun()


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

if page == "Dashboard":
    st.title("Dashboard")
    st.caption("Übersicht über das inventarisierte Material im OV Merseburg.")

    total_items = rows("SELECT COUNT(*) AS n FROM inventory_items")[0]["n"]
    available = rows("SELECT COUNT(*) AS n FROM inventory_items WHERE status = 'Verfügbar'")[0]["n"]
    issued = rows("SELECT COUNT(*) AS n FROM inventory_items WHERE status = 'Ausgegeben'")[0]["n"]
    attention = rows(
        "SELECT COUNT(*) AS n FROM inventory_items WHERE status IN ('Defekt', 'In Reparatur', 'Verloren')"
    )[0]["n"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Inventargegenstände", total_items)
    c2.metric("Verfügbar", available)
    c3.metric("Ausgegeben", issued)
    c4.metric("Klärungsbedarf", attention)

    st.subheader("Zuletzt erfasste Bewegungen")
    recent = rows(
        """SELECT m.timestamp, m.movement_type, m.recipient_name, m.notes,
                  i.inventory_number, a.name AS article_name
           FROM movements m
           JOIN inventory_items i ON i.id = m.inventory_item_id
           JOIN articles a ON a.id = i.article_id
           ORDER BY m.id DESC LIMIT 8"""
    )
    if recent:
        st.dataframe(
            [dict(r) for r in recent],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("Noch keine Materialbewegungen erfasst.")

    st.subheader("Bestand nach Lagerort")
    by_location = rows(
        """SELECT COALESCE(l.code, 'Ohne Lagerort') AS lagerort,
                  COUNT(i.id) AS anzahl
           FROM inventory_items i
           LEFT JOIN locations l ON l.id = i.location_id
           GROUP BY l.code ORDER BY lagerort"""
    )
    if by_location:
        st.bar_chart({r["lagerort"]: r["anzahl"] for r in by_location})
    else:
        st.info("Noch keine Inventargegenstände vorhanden.")


# ---------------------------------------------------------------------------
# Artikelstamm
# ---------------------------------------------------------------------------

elif page == "Artikel":
    st.title("Artikelverwaltung")
    st.caption("Artikelstammdaten beschreiben einen Materialtyp. Einzelne Exemplare werden unter Inventar geführt.")

    tab_list, tab_new = st.tabs(["Artikelübersicht", "Artikel anlegen"])

    with tab_list:
        articles = rows(
            """SELECT a.id, a.article_number, a.name, c.code AS category_code,
                      c.name AS category, a.manufacturer, a.model,
                      COUNT(i.id) AS inventory_count
               FROM articles a
               JOIN categories c ON c.id = a.category_id
               LEFT JOIN inventory_items i ON i.article_id = a.id
               GROUP BY a.id ORDER BY a.article_number"""
        )
        if articles:
            st.dataframe([dict(r) for r in articles], use_container_width=True, hide_index=True)
        else:
            st.info("Noch keine Artikel angelegt.")

    with tab_new:
        categories = rows("SELECT id, code, name FROM categories ORDER BY code")
        with st.form("new_article", clear_on_submit=True):
            st.subheader("Neuen Artikelstamm anlegen")
            col1, col2 = st.columns(2)
            article_number = col1.text_input("Artikelnummer *", placeholder="z. B. WZG-001")
            name = col2.text_input("Bezeichnung *", placeholder="z. B. Akkuschrauber")
            category_label = st.selectbox(
                "Kategorie *",
                options=[f"{c['id']}|{c['code']} · {c['name']}" for c in categories],
                format_func=lambda x: x.split("|", 1)[1],
            ) if categories else None
            col3, col4 = st.columns(2)
            manufacturer = col3.text_input("Hersteller")
            model = col4.text_input("Modell / Typ")
            manufacturer_number = st.text_input("Herstellerartikelnummer")
            description = st.text_area("Beschreibung")
            submitted = st.form_submit_button("Artikel speichern", type="primary")
            if submitted:
                if not article_number.strip() or not name.strip() or not category_label:
                    st.error("Bitte Artikelnummer, Bezeichnung und Kategorie ausfüllen.")
                else:
                    try:
                        category_id = int(category_label.split("|", 1)[0])
                        execute(
                            """INSERT INTO articles
                               (article_number, name, category_id, manufacturer, model,
                                manufacturer_article_number, description, created_at)
                               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                            (article_number.strip(), name.strip(), category_id,
                             manufacturer.strip() or None, model.strip() or None,
                             manufacturer_number.strip() or None, description.strip() or None,
                             datetime.now().isoformat(timespec="seconds")),
                        )
                        st.success("Artikelstammdatensatz wurde angelegt.")
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("Diese Artikelnummer existiert bereits.")

    st.divider()
    st.subheader("Kategorien")
    with st.expander("Kategorie hinzufügen"):
        with st.form("new_category", clear_on_submit=True):
            c1, c2 = st.columns(2)
            code = c1.text_input("Kürzel", placeholder="z. B. WZG")
            category_name = c2.text_input("Bezeichnung", placeholder="z. B. Werkzeuge")
            if st.form_submit_button("Kategorie speichern"):
                if not code.strip() or not category_name.strip():
                    st.error("Bitte Kürzel und Bezeichnung angeben.")
                else:
                    try:
                        execute("INSERT INTO categories(code, name) VALUES (?, ?)",
                                (code.strip().upper(), category_name.strip()))
                        st.success("Kategorie angelegt.")
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("Das Kategorienkürzel existiert bereits.")


# ---------------------------------------------------------------------------
# Inventar
# ---------------------------------------------------------------------------

elif page == "Inventar":
    st.title("Inventar")
    st.caption("Jeder physische Gegenstand besitzt eine eigene Inventarnummer und ist einem Artikelstamm zugeordnet.")

    tab_overview, tab_add = st.tabs(["Inventarübersicht", "Gegenstand erfassen"])

    with tab_overview:
        search = st.text_input("Inventar durchsuchen", placeholder="Inventarnummer, Bezeichnung, Artikelnummer oder Lagerort")
        inventory = rows(inventory_query() + " ORDER BY i.inventory_number")
        if search.strip():
            needle = f"%{search.strip()}%"
            inventory = rows(
                inventory_query() +
                """ WHERE i.inventory_number LIKE ? OR a.name LIKE ?
                    OR a.article_number LIKE ? OR l.code LIKE ?
                    ORDER BY i.inventory_number""",
                (needle, needle, needle, needle),
            )
        if inventory:
            display = []
            for r in inventory:
                display.append({
                    "Inventarnummer": r["inventory_number"],
                    "Artikel": r["article_name"],
                    "Artikelnummer": r["article_number"],
                    "Kategorie": r["category"],
                    "Lagerort": r["location_code"] or "–",
                    "Zustand": r["condition"],
                    "Status": r["status"],
                    "Seriennummer": r["serial_number"] or "–",
                })
            st.dataframe(display, use_container_width=True, hide_index=True)
        else:
            st.info("Keine passenden Inventargegenstände gefunden.")

    with tab_add:
        articles = get_article_options()
        locations = get_location_options()
        if not articles:
            st.warning("Lege zuerst einen Artikelstammdatensatz an.")
        elif not locations:
            st.warning("Lege zuerst einen Lagerort an.")
        else:
            with st.form("new_inventory_item", clear_on_submit=True):
                st.subheader("Neuen Inventargegenstand erfassen")
                article_choice = st.selectbox(
                    "Artikelstammdatensatz *",
                    [f"{a['id']}|{label_for_article(a)}" for a in articles],
                    format_func=lambda x: x.split("|", 1)[1],
                )
                inventory_number = st.text_input("Inventarnummer *", placeholder="z. B. WZG-001-001")
                location_choice = st.selectbox(
                    "Aktueller Lagerort *",
                    [f"{l['id']}|{label_for_location(l)}" for l in locations],
                    format_func=lambda x: x.split("|", 1)[1],
                )
                c1, c2 = st.columns(2)
                serial_number = c1.text_input("Seriennummer")
                condition = c2.selectbox("Zustand", ["Neu", "Sehr gut", "Gut", "Gebraucht", "Defekt"])
                c3, c4 = st.columns(2)
                acquisition_date = c3.date_input("Anschaffungsdatum", value=None)
                acquisition_price = c4.number_input("Anschaffungspreis (€)", min_value=0.0, step=10.0, value=0.0)
                notes = st.text_area("Bemerkung")
                submitted = st.form_submit_button("Inventargegenstand speichern", type="primary")
                if submitted:
                    if not inventory_number.strip():
                        st.error("Bitte eine Inventarnummer eintragen.")
                    else:
                        try:
                            article_id = int(article_choice.split("|", 1)[0])
                            location_id = int(location_choice.split("|", 1)[0])
                            execute(
                                """INSERT INTO inventory_items
                                   (inventory_number, article_id, location_id, serial_number,
                                    condition, status, acquisition_date, acquisition_price,
                                    notes, created_at)
                                   VALUES (?, ?, ?, ?, ?, 'Verfügbar', ?, ?, ?, ?)""",
                                (inventory_number.strip(), article_id, location_id,
                                 serial_number.strip() or None, condition,
                                 acquisition_date.isoformat() if acquisition_date else None,
                                 acquisition_price if acquisition_price > 0 else None,
                                 notes.strip() or None, datetime.now().isoformat(timespec="seconds")),
                            )
                            st.success("Inventargegenstand wurde angelegt.")
                            st.rerun()
                        except sqlite3.IntegrityError:
                            st.error("Diese Inventarnummer existiert bereits.")


# ---------------------------------------------------------------------------
# Lagerorte
# ---------------------------------------------------------------------------

elif page == "Lagerorte":
    st.title("Lagerorte")
    st.caption("Lagerorte können hierarchisch organisiert und mit QR-Codes gekennzeichnet werden.")

    tab_locations, tab_create = st.tabs(["Lagerortübersicht", "Lagerort anlegen"])
    with tab_locations:
        locations = rows(
            """SELECT l.id, l.code, l.name, p.code AS parent_code, l.qr_code_id, l.active,
                      (SELECT COUNT(*) FROM inventory_items i WHERE i.location_id = l.id) AS item_count
               FROM locations l LEFT JOIN locations p ON p.id = l.parent_id
               ORDER BY l.code"""
        )
        if locations:
            st.dataframe(
                [{
                    "Lagerortkennung": r["code"],
                    "Bezeichnung": r["name"],
                    "Übergeordneter Lagerort": r["parent_code"] or "–",
                    "QR-Code-ID": r["qr_code_id"] or "–",
                    "Inventargegenstände": r["item_count"],
                    "Aktiv": "Ja" if r["active"] else "Nein",
                } for r in locations],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("Noch keine Lagerorte angelegt.")

        selected_code = st.selectbox(
            "Lagerortdetails anzeigen",
            options=[""] + [r["code"] for r in locations],
            format_func=lambda x: "Bitte Lagerort auswählen" if not x else x,
        )
        if selected_code:
            selected = rows("SELECT id, name FROM locations WHERE code = ?", (selected_code,))[0]
            contents = rows(
                inventory_query() + " WHERE i.location_id = ? ORDER BY i.inventory_number",
                (selected["id"],),
            )
            st.markdown(f"**Inhalt von {selected_code} · {selected['name']}**")
            if contents:
                st.dataframe(
                    [{"Inventarnummer": r["inventory_number"], "Artikel": r["article_name"],
                      "Status": r["status"], "Zustand": r["condition"]} for r in contents],
                    use_container_width=True, hide_index=True,
                )
            else:
                st.info("An diesem Lagerort sind aktuell keine Gegenstände zugeordnet.")

    with tab_create:
        parents = rows("SELECT id, code, name FROM locations WHERE active = 1 ORDER BY code")
        with st.form("new_location", clear_on_submit=True):
            st.subheader("Neuen Lagerort anlegen")
            c1, c2 = st.columns(2)
            code = c1.text_input("Lagerortkennung *", placeholder="z. B. SM-R03-01")
            name = c2.text_input("Bezeichnung *", placeholder="z. B. Fachboden 01")
            parent_options = [""] + [f"{p['id']}|{p['code']} · {p['name']}" for p in parents]
            parent_choice = st.selectbox(
                "Übergeordneter Lagerort",
                parent_options,
                format_func=lambda x: "Keiner (oberste Ebene)" if not x else x.split("|", 1)[1],
            )
            qr_code_id = st.text_input("QR-Code-ID", placeholder="z. B. LOC-SM-R03-01")
            submitted = st.form_submit_button("Lagerort speichern", type="primary")
            if submitted:
                if not code.strip() or not name.strip():
                    st.error("Bitte Lagerortkennung und Bezeichnung ausfüllen.")
                else:
                    parent_id = int(parent_choice.split("|", 1)[0]) if parent_choice else None
                    try:
                        execute(
                            "INSERT INTO locations(code, name, parent_id, qr_code_id) VALUES (?, ?, ?, ?)",
                            (code.strip().upper(), name.strip(), parent_id, qr_code_id.strip() or None),
                        )
                        st.success("Lagerort wurde angelegt.")
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("Lagerortkennung oder QR-Code-ID existiert bereits.")


# ---------------------------------------------------------------------------
# Materialbewegungen
# ---------------------------------------------------------------------------

elif page == "Bewegungen":
    st.title("Materialbewegungen")
    st.caption("Ausgaben, Rücknahmen, Umlagerungen und Statusänderungen werden historisch festgehalten.")

    tab_new, tab_history = st.tabs(["Bewegung erfassen", "Bewegungshistorie"])
    with tab_new:
        inventory = rows(
            inventory_query() + " ORDER BY i.inventory_number"
        )
        locations = get_location_options()
        if not inventory:
            st.info("Lege zuerst Inventargegenstände an.")
        else:
            with st.form("movement_form", clear_on_submit=True):
                item_choice = st.selectbox(
                    "Inventargegenstand *",
                    [f"{r['id']}|{r['inventory_number']} · {r['article_name']} · {r['status']}" for r in inventory],
                    format_func=lambda x: x.split("|", 1)[1],
                )
                movement_type = st.selectbox(
                    "Vorgang",
                    ["Ausgabe", "Rücknahme", "Umlagerung", "Defekt melden", "Reparatur begonnen",
                     "Reparatur abgeschlossen", "Verlust", "Aussonderung"],
                )
                recipient_name = st.text_input("Empfänger", placeholder="Bei Ausgabe: Name des Empfängers")
                location_options = [f"{l['id']}|{label_for_location(l)}" for l in locations]
                destination_choice = st.selectbox(
                    "Ziel-Lagerort (bei Rücknahme / Umlagerung)",
                    [""] + location_options,
                    format_func=lambda x: "Nicht zutreffend" if not x else x.split("|", 1)[1],
                )
                notes = st.text_area("Bemerkung")
                submitted = st.form_submit_button("Bewegung speichern", type="primary")

                if submitted:
                    item_id = int(item_choice.split("|", 1)[0])
                    current = rows("SELECT id, location_id, status FROM inventory_items WHERE id = ?", (item_id,))[0]
                    target_location_id = int(destination_choice.split("|", 1)[0]) if destination_choice else None
                    movement_error = None
                    new_status = current["status"]
                    new_location_id = current["location_id"]
                    from_location_id = current["location_id"]
                    to_location_id = None
                    recipient = recipient_name.strip() or None

                    if movement_type == "Ausgabe":
                        if current["status"] != "Verfügbar":
                            movement_error = "Nur verfügbare Gegenstände können ausgegeben werden."
                        elif not recipient:
                            movement_error = "Bitte den Empfänger der Ausgabe eintragen."
                        else:
                            new_status = "Ausgegeben"
                            new_location_id = None
                    elif movement_type == "Rücknahme":
                        if current["status"] != "Ausgegeben":
                            movement_error = "Eine Rücknahme ist nur bei ausgegebenen Gegenständen möglich."
                        elif not target_location_id:
                            movement_error = "Bitte den Rücknahme-Lagerort auswählen."
                        else:
                            new_status = "Verfügbar"
                            new_location_id = target_location_id
                            to_location_id = target_location_id
                    elif movement_type == "Umlagerung":
                        if current["status"] != "Verfügbar":
                            movement_error = "Nur verfügbare Gegenstände können umgelagert werden."
                        elif not target_location_id:
                            movement_error = "Bitte den Ziel-Lagerort auswählen."
                        elif target_location_id == current["location_id"]:
                            movement_error = "Der Gegenstand befindet sich bereits an diesem Lagerort."
                        else:
                            new_location_id = target_location_id
                            to_location_id = target_location_id
                    elif movement_type == "Defekt melden":
                        new_status = "Defekt"
                    elif movement_type == "Reparatur begonnen":
                        new_status = "In Reparatur"
                    elif movement_type == "Reparatur abgeschlossen":
                        new_status = "Verfügbar"
                    elif movement_type == "Verlust":
                        new_status = "Verloren"
                        new_location_id = None
                    elif movement_type == "Aussonderung":
                        new_status = "Ausgesondert"
                        new_location_id = None

                    if movement_error:
                        st.error(movement_error)
                    else:
                        now = datetime.now().isoformat(timespec="seconds")
                        with connect() as con:
                            con.execute(
                                """INSERT INTO movements
                                   (inventory_item_id, movement_type, from_location_id,
                                    to_location_id, recipient_name, notes, timestamp)
                                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                                (item_id, movement_type, from_location_id, to_location_id,
                                 recipient if movement_type == "Ausgabe" else None,
                                 notes.strip() or None, now),
                            )
                            con.execute(
                                "UPDATE inventory_items SET status = ?, location_id = ? WHERE id = ?",
                                (new_status, new_location_id, item_id),
                            )
                        st.success("Materialbewegung wurde gespeichert.")
                        st.rerun()

    with tab_history:
        history = rows(
            """SELECT m.timestamp, m.movement_type, i.inventory_number,
                      a.name AS article_name, fl.code AS from_code, tl.code AS to_code,
                      m.recipient_name, m.notes
               FROM movements m
               JOIN inventory_items i ON i.id = m.inventory_item_id
               JOIN articles a ON a.id = i.article_id
               LEFT JOIN locations fl ON fl.id = m.from_location_id
               LEFT JOIN locations tl ON tl.id = m.to_location_id
               ORDER BY m.id DESC"""
        )
        if history:
            st.dataframe(
                [{
                    "Zeitpunkt": r["timestamp"],
                    "Vorgang": r["movement_type"],
                    "Inventarnummer": r["inventory_number"],
                    "Gegenstand": r["article_name"],
                    "Von": r["from_code"] or "–",
                    "Nach": r["to_code"] or "–",
                    "Empfänger": r["recipient_name"] or "–",
                    "Bemerkung": r["notes"] or "–",
                } for r in history],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("Noch keine Bewegungen vorhanden.")


# ---------------------------------------------------------------------------
# Dokumente
# ---------------------------------------------------------------------------

elif page == "Dokumente":
    st.title("Dokumentenverwaltung")
    st.caption("Dokumente können einem Artikelstammdatensatz oder einem konkreten Inventargegenstand zugeordnet werden.")

    tab_add, tab_list = st.tabs(["Dokument erfassen", "Dokumentenübersicht"])
    with tab_add:
        articles = get_article_options()
        inventory = rows(inventory_query() + " ORDER BY i.inventory_number")
        uploaded = st.file_uploader(
            "Beleg / Dokument hochladen",
            type=["pdf", "jpg", "jpeg", "png"],
            help="Der Prototyp speichert die Datei lokal im Ordner prototype_data/uploads.",
        )
        c1, c2 = st.columns(2)
        document_type = c1.selectbox(
            "Dokumenttyp",
            ["Rechnung", "Lieferschein", "Bedienungsanleitung", "Prüfprotokoll", "Foto", "Sonstiges"],
        )
        document_date = c2.date_input("Belegdatum", value=None)
        external_number = st.text_input("Externe Belegnummer")
        target_type = st.radio("Zuordnung", ["Artikelstamm", "Inventargegenstand"], horizontal=True)
        target_id = None
        if target_type == "Artikelstamm" and articles:
            choice = st.selectbox(
                "Artikel",
                [f"{a['id']}|{label_for_article(a)}" for a in articles],
                format_func=lambda x: x.split("|", 1)[1],
            )
            target_id = int(choice.split("|", 1)[0])
        elif target_type == "Inventargegenstand" and inventory:
            choice = st.selectbox(
                "Inventargegenstand",
                [f"{r['id']}|{r['inventory_number']} · {r['article_name']}" for r in inventory],
                format_func=lambda x: x.split("|", 1)[1],
            )
            target_id = int(choice.split("|", 1)[0])
        else:
            st.info("Für diese Zuordnung ist noch kein passender Datensatz vorhanden.")
        doc_notes = st.text_area("Bemerkung")
        if st.button("Dokument speichern", type="primary", disabled=uploaded is None or target_id is None):
            safe_name = Path(uploaded.name).name.replace(" ", "_")
            unique_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}_{safe_name}"
            file_path = UPLOAD_DIR / unique_name
            file_path.write_bytes(uploaded.getvalue())
            article_id = target_id if target_type == "Artikelstamm" else None
            inventory_item_id = target_id if target_type == "Inventargegenstand" else None
            execute(
                """INSERT INTO documents
                   (file_name, stored_path, mime_type, document_type, external_number,
                    document_date, article_id, inventory_item_id, notes, uploaded_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (uploaded.name, str(file_path), uploaded.type, document_type,
                 external_number.strip() or None,
                 document_date.isoformat() if document_date else None,
                 article_id, inventory_item_id, doc_notes.strip() or None,
                 datetime.now().isoformat(timespec="seconds")),
            )
            st.success("Dokument wurde gespeichert.")
            st.rerun()

    with tab_list:
        docs = rows(
            """SELECT d.*, a.article_number, a.name AS article_name,
                      i.inventory_number
               FROM documents d
               LEFT JOIN articles a ON a.id = d.article_id
               LEFT JOIN inventory_items i ON i.id = d.inventory_item_id
               ORDER BY d.id DESC"""
        )
        if docs:
            for d in docs:
                target = (
                    f"Artikel: {d['article_number']} · {d['article_name']}"
                    if d["article_id"] else
                    f"Inventar: {d['inventory_number']}"
                )
                with st.expander(f"{d['document_type']} · {d['file_name']}"):
                    st.write(f"**Zuordnung:** {target}")
                    st.write(f"**Belegnummer:** {d['external_number'] or '–'}")
                    st.write(f"**Belegdatum:** {d['document_date'] or '–'}")
                    st.write(f"**Bemerkung:** {d['notes'] or '–'}")
                    path = Path(d["stored_path"])
                    if path.exists():
                        st.download_button(
                            "Datei öffnen / herunterladen",
                            data=path.read_bytes(),
                            file_name=d["file_name"],
                            mime=d["mime_type"] or "application/octet-stream",
                            key=f"download_doc_{d['id']}",
                        )
        else:
            st.info("Noch keine Dokumente hinterlegt.")


st.divider()
st.caption(
    "THW Lagerverwaltung · Prototyp 0.2 · Lokale SQLite-Demodaten. "
    "Noch keine produktive Benutzerverwaltung, API oder PostgreSQL-Anbindung."
)
