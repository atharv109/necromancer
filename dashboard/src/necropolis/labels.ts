/**
 * Which districts carry a name. Kept free of three.js so the home page bundle
 * can filter its DOM labels without loading the 3D world.
 */

/** the versioneer crypt is a hero prop, so its district carries no billboard label */
export const CRYPT_KILLER = 'configparser / versioneer.py'

/** a district gets a name only when it has one and is not the crypt */
export const isSignedDistrict = (killer: string | null, label: string | null): boolean =>
  Boolean(label) && killer !== CRYPT_KILLER
