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
