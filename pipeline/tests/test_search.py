import sqlite3
import unittest
from pathlib import Path

import duckdb

PIPELINE = Path(__file__).resolve().parents[1]


class SearchTests(unittest.TestCase):
    def test_entities_and_public_officials_share_accent_insensitive_index(self) -> None:
        with duckdb.connect() as con:
            con.execute("""
                create table orgs as select * from (values
                    ('Croix-Rouge française', 'Association', '775672272', null, 0, 0, 100),
                    ('ELECTRICITE DE FRANCE', 'Société commerciale', '552081317', null,
                        900, 0, 0)) t(name, kind, siren, activity,
                    won_amount, awarded_amount, grants_amount);
                create table identities as select * from (values
                    ('775672272', 'CRF'), ('552081317', 'EDF')) t(siren, acronym);
                create table communes as select * from (values
                    ('Lyon', '69123', 'Rhône', '69', 500000),
                    ('Œuilly', '02566', 'Aisne', '02', 300),
                    ('Saint-Ouen-sur-Seine', '93070', 'Seine-Saint-Denis', '93', 51000),
                    ('Saint-Ouen-l''Aumône', '95572', 'Val-d''Oise', '95', 24000))
                    t(name, insee, department_name, department_code, population);
                create table commune_postcodes as select * from (values
                    ('69001', '69123'), ('93400', '93070'), ('95310', '95572'))
                    t(postcode, insee);
                create table public_people as select 'PA1' as id,
                    'Élodie Députée' as display_name, 'deputy' as role_kind,
                    'Rhône' as territory_label, null as group_label, 1 as active;
                create table administrations (id varchar, head_name varchar,
                    head_role varchar, name_public varchar, siren varchar,
                    category varchar, acronym varchar);
                insert into administrations values
                    ('presidence','Emmanuel MACRON','Président de la République','Présidence',
                        null, null, null),
                    ('matignon','Sébastien LECORNU','Premier ministre','Premier ministre',
                        null, null, null),
                    ('justice','Gérald DARMANIN','Ministre','Ministère de la Justice',
                        null, null, null),
                    ('culture','Catherine PÉGARD','Ministre','Ministère de la Culture',
                        null, null, null),
                    ('service',null,null,'Service', null, 'Préfecture', 'SGAR'),
                    ('edf-service',null,null,'Électricité', '552081317', null, null);
            """)
            con.execute((PIPELINE / "sql/80_search.sql").read_text())
            rows = con.execute("select * from search").fetchall()
        with sqlite3.connect(":memory:") as db:
            db.executescript((PIPELINE / "schema.sql").read_text())
            db.executemany("insert into search values (?,?,?,?,?,?)", rows)
            for query, expected in [
                ('"croix"* "rouge"*', ("Association", "775672272")),
                ('"LYON"*', ("Commune", "69123")),
                ('"elodie"* "deputee"*', ("Élu", "PA1")),
                ('"ÉLODIE"*', ("Élu", "PA1")),
                ('"macron"*', ("Responsable public", "presidence")),
                ('"sebastien"* "lecornu"*', ("Responsable public", "matignon")),
                ('"darmanin"*', ("Responsable public", "justice")),
                ('"pegard"*', ("Responsable public", "culture")),
                ('"edf"*', ("Société commerciale", "552081317")),
                ('"sgar"*', ("Service public", "service")),
                ('"oeuilly"*', ("Commune", "02566")),
                ('"œuilly"*', ("Commune", "02566")),
                ('"saint"* "ouen"* "93"*', ("Commune", "93070")),
                ('"saint"* "ouen"* "95310"*', ("Commune", "95572")),
                ('"lyon"* "69001"*', ("Commune", "69123")),
            ]:
                with self.subTest(query=query):
                    self.assertEqual(
                        db.execute(
                            "select kind,ref from search where search match ?", [query]
                        ).fetchone(),
                        expected,
                    )
            self.assertEqual(
                db.execute("select detail from search where kind='Élu'").fetchone(),
                ("Député ou députée · Rhône",),
            )
            self.assertEqual(
                db.execute("select name from search where ref='02566'").fetchone(), ("Œuilly",)
            )
            self.assertEqual(
                db.execute("select ref from search where kind='Service public'").fetchall(),
                [("presidence",), ("matignon",), ("justice",), ("culture",), ("service",)],
            )
