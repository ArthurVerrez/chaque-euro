import { normalizeSearch } from "./topics.ts";

const IDS = {
  commune: "[0-9][0-9AB][0-9]{3}",
  departement: "[0-9]{2}|2[AB]|97[1-6]",
  organisation: "[0-9]{9}",
  administration: "[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}",
  person: "SEN[0-9]{4}-[0-9]+|[A-Z]+[0-9][0-9A-Z]*",
  localExecutive: "RNE[0-9a-f]+",
  ballot: "SEN[0-9]{4}-[0-9]+|[A-Z0-9]+",
  dossier: "(?:an|senat|dole)-[A-Za-z0-9]+",
  candidate: "[A-Z]+[0-9]{4}-[0-9]+|[0-9]+",
};

export type EntityKind = keyof typeof IDS;

const PATTERNS = Object.fromEntries(
  Object.entries(IDS).map(([kind, id]) => [kind, new RegExp(`^(${id})(?:-[a-z0-9-]*)?$`)]),
) as Record<EntityKind, RegExp>;

export const slugify = (name: string) =>
  (normalizeSearch(name).match(/[a-z0-9]+/g) ?? []).slice(0, 8).join("-");

const ref = (id: string, name: string) => [id, slugify(name)].filter(Boolean).join("-");

export function parseRef(kind: EntityKind, param = ""): string | null {
  return PATTERNS[kind].exec(param)?.[1] ?? null;
}

export const communePath = (insee: string, name: string) => `/commune/${ref(insee, name)}`;
export const departementPath = (code: string, name: string) => `/departement/${ref(code, name)}`;
export const organisationPath = (siren: string, name: string) =>
  `/organisation/${ref(siren, name)}`;
export const administrationPath = (id: string, name: string) => `/administrations/${ref(id, name)}`;
export const personPath = (id: string, name: string) => `/elus/${ref(id, name)}`;
export const localExecutivePath = (id: string, name: string) => `/elus/locaux/${ref(id, name)}`;
export const ballotPath = (id: string, title: string) => `/votes/${ref(id, title)}`;
export const dossierPath = (id: string, title: string) => `/documents/dossiers/${ref(id, title)}`;
export const campaignPath = (election: string, id: string, name: string) =>
  `/campagnes/${election}/${ref(id, name)}`;
