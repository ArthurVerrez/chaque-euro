import assert from "node:assert/strict";
import { test } from "node:test";
import { communePath, dossierPath, parseRef, personPath, slugify } from "../src/lib/paths.ts";

test("builds readable paths from the id and the name", () => {
  assert.equal(communePath("69123", "Lyon"), "/commune/69123-lyon");
  assert.equal(personPath("SEN2024-1", "Hervé Œuvrard"), "/elus/SEN2024-1-herve-oeuvrard");
  assert.equal(slugify("Ελλάδα & Cie S.A.S."), "cie-s-a-s");
  assert.equal(slugify("a b c d e f g h i j"), "a-b-c-d-e-f-g-h");
});

test("reads the id back with or without a slug", () => {
  assert.equal(parseRef("commune", "69123-lyon"), "69123");
  assert.equal(parseRef("commune", "2A004"), "2A004");
  assert.equal(parseRef("departement", "2A-corse-du-sud"), "2A");
  assert.equal(parseRef("person", "SEN2024-1-herve-oeuvrard"), "SEN2024-1");
  assert.equal(parseRef("dossier", "senat-60226"), "senat-60226");
  assert.equal(
    parseRef("dossier", dossierPath("an-DLR5L17N54556", "Projet de loi").split("/").at(-1)),
    "an-DLR5L17N54556",
  );
  assert.equal(
    parseRef("administration", "0001945a-3c57-4271-b3cd-38ce8ff2c696-dila"),
    "0001945a-3c57-4271-b3cd-38ce8ff2c696",
  );
  assert.equal(parseRef("commune", "lyon"), null);
  assert.equal(parseRef("organisation", "12345678-x"), null);
});
