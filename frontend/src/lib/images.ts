/** Only web addresses to ordinary picture formats can be shown; storage keys and GeoTIFFs cannot. */
export const isWebImage = (ref: string) => /^https?:\/\/[^?#]+\.(png|jpe?g|webp)([?#].*)?$/i.test(ref);
