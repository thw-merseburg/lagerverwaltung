import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

# ---------------------------------------------------------------------
# THW Lagerverwaltung – klickbarer Prototyp
# Datenhaltung: SQLite (für Demonstration/Testbetrieb)
# ---------------------------------------------------------------------

APP_DIR = Path(__file__).parent
DB_PATH = APP_DIR / "lagerverwaltung_demo.db"

st.set_page_config(
    page_title="THW Lagerverwaltung | OV Merseburg",
    page_icon="📦",
    layout="wide",
)

# Dezente, neutrale Gestaltung; Streamlit übernimmt das responsive Layout.
st.markdown(
    """
    <style>
      .block-container {padding-top: 2rem; padding-bottom: 3rem;}
      div[data-testid="stMetric"] {
        border: 1px solid rgba(128,128,128,.22);
        border-radius: .6rem;
        padding: .8rem 1rem;
      }
      .prototype-note {font-size: .85rem; opacity: .7;}
    </style>
    """,
    unsafe_allow_html=True,
)


def connect():
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


@contextmanager
def db():
    con = connect()
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def init_db():
    with db() as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE
            );

            CREATE TABLE IF NOT EXISTS locations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                parent_id INTEGER REFERENCES locations(id),
                active INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                article_number TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                category_id INTEGER REFERENCES categories(id),
                tracking_mode TEXT NOT NULL CHECK(tracking_mode IN ('quantity', 'individual')),
                unit TEXT NOT NULL DEFAULT 'Stück',
                description TEXT DEFAULT '',
                minimum_stock INTEGER NOT NULL DEFAULT 0,
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS stock (
                article_id INTEGER NOT NULL REFERENCES articles(id),
                location_id INTEGER NOT NULL REFERENCES locations(id),
                quantity INTEGER NOT NULL DEFAULT 0 CHECK(quantity >= 0),
                PRIMARY KEY(article_id, location_id)
            );

            CREATE TABLE IF NOT EXISTS assets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                article_id INTEGER NOT NULL REFERENCES articles(id),
                asset_number TEXT NOT NULL UNIQUE,
                serial_number TEXT DEFAULT '',
                condition TEXT NOT NULL DEFAULT 'Einsatzbereit',
                status TEXT NOT NULL DEFAULT 'Verfügbar',
                location_id INTEGER REFERENCES locations(id),
                note TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                article_id INTEGER NOT NULL REFERENCES articles(id),
                location_id INTEGER REFERENCES locations(id),
                booking_type TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                user_name TEXT NOT NULL,
                purpose TEXT DEFAULT '',
                note TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );
            """
        )

        # Beispieldaten nur beim ersten Start einspielen.
        count = con.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
        if count == 0:
            categories = [
                "Elektromaterial", "Handwerkzeuge", "Maschinen und Geräte",
                "Anschlag- und Hebemittel", "Verbrauchsmaterial",
                "Verkehrssicherung", "Persönliche Schutzausstattung", "Sonstiges",
            ]
            con.executemany("INSERT INTO categories(name) VALUES (?)", [(x,) for x in categories])

            locations = [
                ("R01", "Regal 01", None),
                ("R01-01", "Fachboden 01", "R01"),
                ("R01-02", "Fachboden 02", "R01"),
                ("R02", "Regal 02", None),
                ("S01", "Schrank 01", None),
                ("L01", "Lagerbereich 01", None),
            ]
            loc_ids = {}
            for code, name, parent_code in locations:
                parent_id = loc_ids.get(parent_code)
                cur = con.execute(
                    "INSERT INTO locations(code, name, parent_id) VALUES (?, ?, ?)",
                    (code, name, parent_id),
                )
                loc_ids[code] = cur.lastrowid

            cat_ids = {
                row["name"]: row["id"]
                for row in con.execute("SELECT id, name FROM categories").fetchall()
            }
            demo_articles = [
                ("10001", "Akkuschrauber", "Maschinen und Geräte", "individual", "Gerät", 0,
                 "Beispielartikel für einzeln verwaltete Geräte."),
                ("10002", "Kabeltrommel", "Elektromaterial", "individual", "Stück", 0,
                 "Beispielartikel für einzeln verwaltete Ausrüstung."),
                ("20001", "Kabelbinder", "Verbrauchsmaterial", "quantity", "Stück", 100,
                 "Schwarze Kabelbinder, gemischte Größen."),
                ("20002", "Gewebeklebeband", "Verbrauchsmaterial", "quantity", "Rolle", 5,
                 "Beispielartikel für Mengenverwaltung."),
            ]
            article_ids = {}
            for number, name, cat, mode, unit, minimum, desc in demo_articles:
                cur = con.execute(
                    """INSERT INTO articles
                       (article_number, name, category_id, tracking_mode, unit,
                        minimum_stock, description, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (number, name, cat_ids[cat], mode, unit, minimum, desc, datetime.now().isoformat(timespec="seconds")),
                )
                article_ids[number] = cur.lastrowid

            # Einzelgeräte
            for i in range(1, 4):
                con.execute(
                    """INSERT INTO assets
                       (article_id, asset_number, serial_number, condition, status, location_id)
                       VALUES (?, ?, ?, 'Einsatzbereit', 'Verfügbar', ?)""",
                    (article_ids["10001"], f"AG-10001-{i:02d}", f"DEMO-AK-{i:03d}", loc_ids["R01-01"]),
                )
            for i in range(1, 3):
                con.execute(
                    """INSERT INTO assets
                       (article_id, asset_number, serial_number, condition, status, location_id)
                       VALUES (?, ?, ?, 'Einsatzbereit', 'Verfügbar', ?)""",
                    (article_ids["10002"], f"AG-10002-{i:02d}", f"DEMO-KT-{i:03d}", loc_ids["R02"]),
                )

            # Mengenartikel
            con.execute("INSERT INTO stock(article_id, location_id, quantity) VALUES (?, ?, ?)",
                        (article_ids["20001"], loc_ids["R01-02"], 250))
            con.execute("INSERT INTO stock(article_id, location_id, quantity) VALUES (?, ?, ?)",
                        (article_ids["20002"], loc_ids["S01"], 12))

            con.execute(
                """INSERT INTO bookings
                   (article_id, location_id, booking_type, quantity, user_name, purpose, created_at)
                   VALUES (?, ?, 'Zugang', 250, 'Demo-Benutzer', 'Erstbestand', ?)""",
                (article_ids["20001"], loc_ids["R01-02"], datetime.now().isoformat(timespec="seconds")),
            )
            con.execute(
                """INSERT INTO bookings
                   (article_id, location_id, booking_type, quantity, user_name, purpose, created_at)
                   VALUES (?, ?, 'Zugang', 12, 'Demo-Benutzer', 'Erstbestand', ?)""",
                (article_ids["20002"], loc_ids["S01"], datetime.now().isoformat(timespec="seconds")),
            )


def query_df(sql, params=()):
    with db() as con:
        return pd.read_sql_query(sql, con, params=params)


def get_article_options():
    return query_df(
        """SELECT id, article_number, name, tracking_mode, unit
           FROM articles WHERE active=1 ORDER BY name"""
    )


def article_total(row):
    if row["tracking_mode"] == "individual":
        return int(query_df(
            "SELECT COUNT(*) AS n FROM assets WHERE article_id=?",
            (int(row["id"]),),
        ).iloc[0]["n"])
    return int(query_df(
        "SELECT COALESCE(SUM(quantity), 0) AS n FROM stock WHERE article_id=?",
        (int(row["id"]),),
    ).iloc[0]["n"])


def get_location_label(location_id):
    if location_id is None:
        return "—"
    df = query_df("SELECT code, name FROM locations WHERE id=?", (int(location_id),))
    return f'{df.iloc[0]["code"]} – {df.iloc[0]["name"]}' if not df.empty else "—"


def sidebar():
    st.sidebar.title("📦 THW Lagerverwaltung")
    st.sidebar.caption("Ortsverband Merseburg")
    page = st.sidebar.radio(
        "Navigation",
        ["Dashboard", "Artikel", "Lagerplätze", "Lagerbewegungen", "Einzelgeräte"],
        label_visibility="collapsed",
    )
    st.sidebar.divider()
    st.sidebar.caption("PROTOTYP · ausschließlich Beispieldaten")
    return page


def dashboard():
    st.title("Lagerübersicht")
    st.caption("Ortsverband Merseburg · Schirrmeisterei")

    articles = query_df(
        """SELECT a.*, c.name AS category
           FROM articles a LEFT JOIN categories c ON c.id=a.category_id
           WHERE a.active=1 ORDER BY a.name"""
    )
    locations = query_df("SELECT * FROM locations WHERE active=1")
    bookings = query_df(
        """SELECT b.*, a.name AS article_name, a.article_number
           FROM bookings b JOIN articles a ON a.id=b.article_id
           ORDER BY b.created_at DESC, b.id DESC LIMIT 8"""
    )

    total_assets = int(query_df("SELECT COUNT(*) AS n FROM assets").iloc[0]["n"])
    quantity_total = int(query_df("SELECT COALESCE(SUM(quantity),0) AS n FROM stock").iloc[0]["n"])
    low_stock = 0
    for _, row in articles.iterrows():
        if row["tracking_mode"] == "quantity" and article_total(row) <= int(row["minimum_stock"]):
            low_stock += 1

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Artikelarten", len(articles))
    c2.metric("Einzelgeräte", total_assets)
    c3.metric("Mengenbestand", quantity_total)
    c4.metric("Kritische Bestände", low_stock)

    st.subheader("Letzte Lagerbewegungen")
    if bookings.empty:
        st.info("Noch keine Lagerbewegungen vorhanden.")
    else:
        display = bookings[["created_at", "article_number", "article_name", "booking_type", "quantity", "user_name"]].copy()
        display.columns = ["Zeitpunkt", "Artikelnummer", "Artikel", "Vorgang", "Menge", "Benutzer"]
        st.dataframe(display, use_container_width=True, hide_index=True)

    st.subheader("Bestandsübersicht")
    rows = []
    for _, row in articles.iterrows():
        rows.append({
            "Artikelnummer": row["article_number"],
            "Bezeichnung": row["name"],
            "Kategorie": row["category"] or "—",
            "Verwaltung": "Einzelgerät" if row["tracking_mode"] == "individual" else "Menge",
            "Bestand": article_total(row),
            "Einheit": row["unit"],
            "Mindestbestand": row["minimum_stock"] if row["tracking_mode"] == "quantity" else "—",
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    st.caption(f"{len(locations)} aktive Lagerplätze erfasst.")


def articles_page():
    st.title("Artikelverwaltung")
    st.caption("Artikelstammdaten verwalten und Bestände einsehen.")

    tab_list, tab_new = st.tabs(["Artikelliste", "Artikel anlegen"])

    with tab_list:
        df = query_df(
            """SELECT a.id, a.article_number, a.name, c.name AS category,
                      a.tracking_mode, a.unit, a.minimum_stock, a.description
               FROM articles a LEFT JOIN categories c ON c.id=a.category_id
               WHERE a.active=1 ORDER BY a.article_number"""
        )
        if not df.empty:
            search = st.text_input("Artikel suchen", placeholder="Artikelnummer oder Bezeichnung")
            if search:
                mask = (
                    df["article_number"].str.contains(search, case=False, na=False)
                    | df["name"].str.contains(search, case=False, na=False)
                )
                df = df[mask]
            display = df.copy()
            display["Verwaltung"] = display["tracking_mode"].map(
                {"individual": "Einzelgerät", "quantity": "Mengenartikel"}
            )
            display = display.drop(columns=["id", "tracking_mode", "description"])
            display.columns = ["Artikelnummer", "Bezeichnung", "Kategorie", "Einheit", "Mindestbestand", "Verwaltung"]
            st.dataframe(display, use_container_width=True, hide_index=True)
        else:
            st.info("Noch keine Artikel vorhanden.")

        st.markdown("#### Artikel deaktivieren")
        all_articles = get_article_options()
        if not all_articles.empty:
            labels = {
                int(r.id): f"{r.article_number} – {r.name}"
                for r in all_articles.itertuples()
            }
            selected_id = st.selectbox("Artikel auswählen", list(labels), format_func=lambda x: labels[x], key="deactivate_article")
            if st.button("Artikel deaktivieren", type="secondary"):
                with db() as con:
                    con.execute("UPDATE articles SET active=0 WHERE id=?", (selected_id,))
                st.success("Artikel deaktiviert.")
                st.rerun()

    with tab_new:
        categories = query_df("SELECT id, name FROM categories ORDER BY name")
        if categories.empty:
            st.warning("Lege zuerst eine Kategorie an.")
            return
        cat_map = {r["name"]: int(r["id"]) for _, r in categories.iterrows()}
        with st.form("new_article_form", clear_on_submit=True):
            col1, col2 = st.columns(2)
            number = col1.text_input("Artikelnummer *")
            name = col2.text_input("Bezeichnung *")
            category_name = st.selectbox("Kategorie", list(cat_map))
            mode_label = st.radio("Verwaltungsart", ["Mengenverwaltung", "Einzelverwaltung"], horizontal=True)
            mode = "quantity" if mode_label == "Mengenverwaltung" else "individual"
            unit = st.text_input("Einheit", value="Stück")
            minimum = st.number_input("Mindestbestand", min_value=0, step=1, disabled=(mode == "individual"))
            description = st.text_area("Bemerkung / Beschreibung")
            submitted = st.form_submit_button("Artikel anlegen", type="primary")
        if submitted:
            if not number.strip() or not name.strip():
                st.error("Artikelnummer und Bezeichnung sind Pflichtfelder.")
            else:
                try:
                    with db() as con:
                        con.execute(
                            """INSERT INTO articles
                               (article_number, name, category_id, tracking_mode, unit,
                                minimum_stock, description, created_at)
                               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                            (number.strip(), name.strip(), cat_map[category_name], mode,
                             unit.strip() or "Stück", int(minimum), description.strip(),
                             datetime.now().isoformat(timespec="seconds")),
                        )
                    st.success("Artikel wurde angelegt.")
                    st.rerun()
                except sqlite3.IntegrityError:
                    st.error("Diese Artikelnummer ist bereits vergeben.")


def locations_page():
    st.title("Lagerplätze")
    st.caption("Hierarchische Lagerstruktur der Schirrmeisterei.")

    locs = query_df(
        """SELECT l.id, l.code, l.name, p.code AS parent_code
           FROM locations l LEFT JOIN locations p ON p.id=l.parent_id
           WHERE l.active=1 ORDER BY l.code"""
    )
    if not locs.empty:
        locs.columns = ["ID", "Kennzeichnung", "Bezeichnung", "Übergeordneter Lagerplatz"]
        st.dataframe(locs.drop(columns=["ID"]), use_container_width=True, hide_index=True)
    else:
        st.info("Noch keine Lagerplätze vorhanden.")

    st.divider()
    st.subheader("Lagerplatz anlegen")
    parent_df = query_df("SELECT id, code, name FROM locations WHERE active=1 ORDER BY code")
    parent_options = {"— Kein übergeordneter Lagerplatz —": None}
    for _, r in parent_df.iterrows():
        parent_options[f'{r["code"]} – {r["name"]}'] = int(r["id"])
    with st.form("new_location_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        code = c1.text_input("Kennzeichnung", placeholder="z. B. R03-01")
        name = c2.text_input("Bezeichnung", placeholder="z. B. Fachboden 01")
        parent_label = st.selectbox("Übergeordneter Lagerplatz", list(parent_options))
        submitted = st.form_submit_button("Lagerplatz anlegen", type="primary")
    if submitted:
        if not code.strip() or not name.strip():
            st.error("Kennzeichnung und Bezeichnung sind Pflichtfelder.")
        else:
            try:
                with db() as con:
                    con.execute(
                        "INSERT INTO locations(code, name, parent_id) VALUES (?, ?, ?)",
                        (code.strip().upper(), name.strip(), parent_options[parent_label]),
                    )
                st.success("Lagerplatz angelegt.")
                st.rerun()
            except sqlite3.IntegrityError:
                st.error("Diese Kennzeichnung existiert bereits.")


def bookings_page():
    st.title("Lagerbewegungen")
    st.caption("Zugänge, Entnahmen und Rückgaben für Mengenartikel buchen.")

    articles = get_article_options()
    quantity_articles = articles[articles["tracking_mode"] == "quantity"]
    locations = query_df("SELECT id, code, name FROM locations WHERE active=1 ORDER BY code")
    if quantity_articles.empty or locations.empty:
        st.warning("Für eine Buchung werden mindestens ein Mengenartikel und ein aktiver Lagerplatz benötigt.")
        return

    article_map = {
        int(r.id): f"{r.article_number} – {r.name}"
        for r in quantity_articles.itertuples()
    }
    location_map = {
        int(r.id): f'{r["code"]} – {r["name"]}'
        for _, r in locations.iterrows()
    }
    with st.form("booking_form", clear_on_submit=True):
        article_id = st.selectbox("Artikel", list(article_map), format_func=lambda x: article_map[x])
        location_id = st.selectbox("Lagerplatz", list(location_map), format_func=lambda x: location_map[x])
        booking_type = st.selectbox("Vorgang", ["Zugang", "Entnahme", "Rückgabe", "Bestandskorrektur"])
        quantity = st.number_input("Menge", min_value=1, step=1)
        user_name = st.text_input("Benutzer / Helfer", placeholder="Name des buchenden Helfers")
        purpose = st.text_input("Verwendungszweck", placeholder="Optional")
        note = st.text_area("Bemerkung", placeholder="Optional")
        submitted = st.form_submit_button("Buchung durchführen", type="primary")

    if submitted:
        if not user_name.strip():
            st.error("Bitte einen Benutzer bzw. Helfer eintragen.")
            return
        with db() as con:
            row = con.execute(
                "SELECT quantity FROM stock WHERE article_id=? AND location_id=?",
                (article_id, location_id),
            ).fetchone()
            current = int(row["quantity"]) if row else 0
            if booking_type == "Entnahme" and quantity > current:
                st.error(f"Nicht genügend Bestand vorhanden. Aktueller Bestand: {current}.")
                return
            if booking_type == "Bestandskorrektur":
                # Die eingegebene Menge ist der neue Sollbestand.
                delta = int(quantity) - current
                new_quantity = int(quantity)
            elif booking_type == "Entnahme":
                delta = -int(quantity)
                new_quantity = current + delta
            else:
                delta = int(quantity)
                new_quantity = current + delta

            con.execute(
                """INSERT INTO bookings
                   (article_id, location_id, booking_type, quantity, user_name, purpose, note, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (article_id, location_id, booking_type, delta, user_name.strip(),
                 purpose.strip(), note.strip(), datetime.now().isoformat(timespec="seconds")),
            )
            con.execute(
                """INSERT INTO stock(article_id, location_id, quantity) VALUES (?, ?, ?)
                   ON CONFLICT(article_id, location_id)
                   DO UPDATE SET quantity=excluded.quantity""",
                (article_id, location_id, new_quantity),
            )
        st.success(f"Buchung gespeichert. Neuer Bestand: {new_quantity}.")
        st.rerun()

    st.divider()
    st.subheader("Buchungshistorie")
    history = query_df(
        """SELECT b.created_at, a.article_number, a.name AS article, l.code AS location,
                  b.booking_type, b.quantity, b.user_name, b.purpose, b.note
           FROM bookings b
           JOIN articles a ON a.id=b.article_id
           LEFT JOIN locations l ON l.id=b.location_id
           ORDER BY b.created_at DESC, b.id DESC"""
    )
    if not history.empty:
        history.columns = ["Zeitpunkt", "Artikelnummer", "Artikel", "Lagerplatz", "Vorgang",
                           "Bestandsänderung", "Benutzer", "Verwendungszweck", "Bemerkung"]
        st.dataframe(history, use_container_width=True, hide_index=True)
    else:
        st.info("Noch keine Buchungen vorhanden.")


def assets_page():
    st.title("Einzelgeräte")
    st.caption("Individuell verwaltete Geräte und Ausrüstungsgegenstände.")

    df = query_df(
        """SELECT a.asset_number, ar.article_number, ar.name, a.serial_number,
                  a.condition, a.status, l.code AS location, a.note
           FROM assets a JOIN articles ar ON ar.id=a.article_id
           LEFT JOIN locations l ON l.id=a.location_id
           ORDER BY ar.name, a.asset_number"""
    )
    if not df.empty:
        df.columns = ["Inventarnummer", "Artikelnummer", "Artikel", "Seriennummer",
                      "Zustand", "Status", "Lagerplatz", "Bemerkung"]
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Noch keine Einzelgeräte vorhanden.")

    st.divider()
    st.subheader("Einzelgerät erfassen")
    articles = get_article_options()
    individual = articles[articles["tracking_mode"] == "individual"]
    locations = query_df("SELECT id, code, name FROM locations WHERE active=1 ORDER BY code")
    if individual.empty or locations.empty:
        st.warning("Es werden ein Einzelartikel und ein aktiver Lagerplatz benötigt.")
        return
    article_map = {
        int(r.id): f"{r.article_number} – {r.name}"
        for r in individual.itertuples()
    }
    location_map = {
        int(r["id"]): f'{r["code"]} – {r["name"]}'
        for _, r in locations.iterrows()
    }
    with st.form("new_asset_form", clear_on_submit=True):
        article_id = st.selectbox("Artikeltyp", list(article_map))
        asset_number = st.text_input("Inventarnummer", placeholder="z. B. AG-10001-04")
        serial = st.text_input("Seriennummer")
        location_id = st.selectbox("Lagerplatz", list(location_map), format_func=lambda x: location_map[x])
        condition = st.selectbox("Zustand", ["Einsatzbereit", "Eingeschränkt nutzbar", "Defekt", "In Prüfung"])
        note = st.text_input("Bemerkung")
        submitted = st.form_submit_button("Einzelgerät speichern", type="primary")
    if submitted:
        if not asset_number.strip():
            st.error("Bitte eine Inventarnummer angeben.")
        else:
            try:
                with db() as con:
                    con.execute(
                        """INSERT INTO assets
                           (article_id, asset_number, serial_number, condition, status, location_id, note)
                           VALUES (?, ?, ?, ?, 'Verfügbar', ?, ?)""",
                        (article_id, asset_number.strip(), serial.strip(), condition, location_id, note.strip()),
                    )
                st.success("Einzelgerät gespeichert.")
                st.rerun()
            except sqlite3.IntegrityError:
                st.error("Diese Inventarnummer ist bereits vergeben.")


# Initialisierung und Navigation
init_db()
page = sidebar()

if page == "Dashboard":
    dashboard()
elif page == "Artikel":
    articles_page()
elif page == "Lagerplätze":
    locations_page()
elif page == "Lagerbewegungen":
    bookings_page()
elif page == "Einzelgeräte":
    assets_page()

st.divider()
st.caption("THW Lagerverwaltung · OV Merseburg · Prototyp mit fiktiven Beispieldaten")
