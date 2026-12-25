import { defineConfig } from 'vocs'

export default defineConfig({
  vite: {
    server: {
      allowedHosts: ['onchaindivers.com'],
    },
  },
  title: 'OnchainDivers',
  description: 'On-chain trading data for Solana, HyperLiquid, Polymarket and Robinhood Chain: every swap by wallet, in ClickHouse',
  topNav: [
    { text: 'Blog', link: 'https://onchaindivers.substack.com/' },
    { text: 'Request Trial', link: 'https://forms.gle/b5Fuuns7jcA3nHKv5' },
    { text: 'Telegram', link: 'https://t.me/inventandchill' },
  ],
  sidebar: [
    { text: 'Introduction', link: '/' },
    {
      text: 'Solana Indexer',
      collapsed: false,
      items: [
        { text: 'Overview', link: '/solana/' },
        { text: 'Getting Started', link: '/solana/getting-started' },
        { text: 'Query Examples', link: '/solana/examples' },
        { text: 'Table Reference', link: '/solana/tables' },
      ],
    },
    {
      text: 'Hyperliquid Indexer',
      collapsed: false,
      items: [
        { text: 'Overview', link: '/hyperliquid/' },
        { text: 'Getting Started', link: '/hyperliquid/getting-started' },
        { text: 'L4 Order Book', link: '/hyperliquid/order-book' },
        { text: 'Query Examples', link: '/hyperliquid/examples' },
        { text: 'Table Reference', link: '/hyperliquid/tables' },
      ],
    },
    {
      text: 'Polymarket Indexer',
      collapsed: false,
      items: [
        { text: 'Overview', link: '/polymarket/' },
        { text: 'Query Examples', link: '/polymarket/examples' },
        { text: 'Table Reference', link: '/polymarket/tables' },
      ],
    },
    {
      text: 'Robinhood Chain Indexer',
      collapsed: false,
      items: [
        { text: 'Overview', link: '/robinhood/' },
        { text: 'Query Examples', link: '/robinhood/examples' },
        { text: 'Table Reference', link: '/robinhood/tables' },
      ],
    },
    {
      text: 'Research',
      collapsed: false,
      items: [
        { text: 'Reliable Pump.fun Creators', link: '/research/reliable-pumpfun-creators' },
        { text: 'Pump.fun Migration Programs', link: '/research/pumpfun-migration-parent-programs' },
        { text: 'Wallet Fingerprint Changes', link: '/research/wallet-fingerprint-changes' },
        { text: 'Best SWQoS for Pump.fun', link: '/research/swqos-providers' },
        { text: 'Best SWQoS for PumpSwap', link: '/research/swqos-providers-pumpswap' },
        { text: 'Best SWQoS for Meteora DLMM', link: '/research/swqos-providers-dlmm' },
        { text: 'Jito Searchers & Snipers', link: '/research/jito-searchers' },
        { text: 'Buying Before the Create', link: '/research/pre-create-buys' },
        { text: 'Anatomy of the ZEC Breakout', link: '/research/zec-breakout' },
        { text: 'Ink in Numbers', link: '/research/ink-chain' },
      ],
    },
    {
      text: 'Education',
      collapsed: false,
      items: [
        { text: 'Funds transfers in indexer', link: '/education/sol-topups-vs-funding-vs-transfers' },
        { text: 'Pump.fun & PumpSwap Fees', link: '/education/pump-fees' },
      ],
    },
    { text: 'Fees API', link: '/fees-api' },
    {
      text: 'Solana Services',
      collapsed: false,
      items: [
        { text: 'Nodes & Low-Latency Feeds', link: '/solana-nodes' },
        { text: 'WSOL Exchange', link: '/services/wsol-exchange' },
      ],
    },
  ],
})
