/** Keep the owner's partner link for EU only. Other storefronts use their own product IDs. */
export function snapmakerReferralUrl (address: string): string {
  const url = new URL(address)
  const regional = ['us.snapmaker.com', 'au.snapmaker.com', 'shop.snapmaker.com'].includes(url.hostname)
  if (url.protocol !== 'https:' || (!regional && !['eu.snapmaker.com', 'snapmaker-eu.myshopify.com'].includes(url.hostname)) || url.username || url.password || url.port) {
    throw new Error('Нужна ссылка магазина Snapmaker.')
  }
  if (regional) return url.href
  url.hostname = 'snapmaker-eu.myshopify.com'
  url.searchParams.set('ref', 'i_v')
  return url.href
}
