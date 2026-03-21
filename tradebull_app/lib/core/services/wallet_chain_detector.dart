/// Detects which blockchain a wallet address belongs to based on format patterns.
class WalletChainDetector {
  static const Map<String, ChainInfo> _detectRules = {};

  static ChainInfo detect(String address) {
    final trimmed = address.trim();

    // Solana — base58, 32-44 chars, no 0x prefix
    if (_isSolana(trimmed)) {
      return const ChainInfo(name: 'Solana', symbol: 'SOL', icon: '◎', colorHex: 0xFF9945FF);
    }

    // Ethereum / EVM compatible (0x + 40 hex chars)
    if (_isEVM(trimmed)) {
      // Try to distinguish by known prefixes / checksums
      return _detectEVMChain(trimmed);
    }

    // Bitcoin — starts with 1, 3, or bc1
    if (_isBitcoin(trimmed)) {
      return const ChainInfo(name: 'Bitcoin', symbol: 'BTC', icon: '₿', colorHex: 0xFFF7931A);
    }

    // Cosmos / ATOM — bech32 with "cosmos1"
    if (trimmed.startsWith('cosmos1')) {
      return const ChainInfo(name: 'Cosmos', symbol: 'ATOM', icon: '⚛', colorHex: 0xFF2E3148);
    }

    // Cardano — starts with "addr1"
    if (trimmed.startsWith('addr1')) {
      return const ChainInfo(name: 'Cardano', symbol: 'ADA', icon: '₳', colorHex: 0xFF0033AD);
    }

    // Polkadot — SS58 format (starts with 1-9 or A-H, 47-48 chars)
    if (_isPolkadot(trimmed)) {
      return const ChainInfo(name: 'Polkadot', symbol: 'DOT', icon: '●', colorHex: 0xFFE6007A);
    }

    return const ChainInfo(name: 'Unknown', symbol: '?', icon: '?', colorHex: 0xFF888888);
  }

  static bool _isSolana(String addr) {
    if (addr.startsWith('0x') || addr.startsWith('1') || addr.startsWith('3') || addr.startsWith('bc1')) return false;
    final base58Chars = RegExp(r'^[1-9A-HJ-NP-Za-km-z]{32,44}$');
    return base58Chars.hasMatch(addr);
  }

  static bool _isEVM(String addr) {
    return RegExp(r'^0x[0-9a-fA-F]{40}$').hasMatch(addr);
  }

  static ChainInfo _detectEVMChain(String addr) {
    // All EVM chains use the same address format; default to Ethereum
    // In production, chain would be determined by connected RPC/network
    return const ChainInfo(name: 'Ethereum / EVM', symbol: 'ETH', icon: '⟠', colorHex: 0xFF627EEA);
  }

  static bool _isBitcoin(String addr) {
    return RegExp(r'^(1|3)[a-km-zA-HJ-NP-Z1-9]{25,34}$').hasMatch(addr) ||
           RegExp(r'^bc1[a-z0-9]{6,87}$').hasMatch(addr);
  }

  static bool _isPolkadot(String addr) {
    return RegExp(r'^[1-9A-HJ-NP-Za-km-z]{47,48}$').hasMatch(addr) && !_isSolana(addr);
  }
}

class ChainInfo {
  final String name;
  final String symbol;
  final String icon;
  final int colorHex;

  const ChainInfo({
    required this.name,
    required this.symbol,
    required this.icon,
    required this.colorHex,
  });

  bool get isUnknown => symbol == '?';
}
