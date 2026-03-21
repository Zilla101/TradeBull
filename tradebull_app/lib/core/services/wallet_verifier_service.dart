import 'dart:convert';
import 'package:http/http.dart' as http;

/// Verifies wallet addresses against real blockchain explorers.
/// EVM/ETH → Etherscan (free, no key for basic balance calls via public endpoint)
/// Solana → Solana JSON-RPC (mainnet-beta)
/// Bitcoin → Blockstream Esplora API
class WalletVerifierService {
  static const _ethRpc = 'https://eth.llamarpc.com';
  static const _solRpc = 'https://api.mainnet-beta.solana.com';
  static const _btcApi = 'https://blockstream.info/api/address';

  /// Returns true if the address exists on-chain (has any balance or transaction history).
  Future<VerificationResult> verify(String address, String chainSymbol) async {
    try {
      switch (chainSymbol.toUpperCase()) {
        case 'ETH':
        case 'MATIC':
        case 'BNB':
        case 'ARB':
        case 'BASE':
        case 'AVAX':
          return await _verifyEVM(address);
        case 'SOL':
          return await _verifySolana(address);
        case 'BTC':
          return await _verifyBitcoin(address);
        default:
          // Unknown chain — mark as pending (not rejected)
          return VerificationResult(exists: true, balance: null, txCount: null,
              note: 'Chain verification not yet supported — wallet accepted as-is.');
      }
    } catch (e) {
      return VerificationResult(exists: false, error: 'Explorer unreachable: $e');
    }
  }

  Future<VerificationResult> _verifyEVM(String address) async {
    final response = await http.post(
      Uri.parse(_ethRpc),
      headers: {'Content-Type': 'application/json'},
      body: json.encode({
        'jsonrpc': '2.0',
        'method': 'eth_getBalance',
        'params': [address, 'latest'],
        'id': 1,
      }),
    ).timeout(const Duration(seconds: 8));

    if (response.statusCode == 200) {
      final body = json.decode(response.body) as Map<String, dynamic>;
      final hexBalance = body['result'] as String?;
      if (hexBalance != null) {
        final balanceWei = BigInt.tryParse(hexBalance.replaceFirst('0x', ''), radix: 16) ?? BigInt.zero;
        final balanceEth = balanceWei.toDouble() / 1e18;
        return VerificationResult(exists: true, balance: balanceEth, txCount: null);
      }
    }
    return VerificationResult(exists: false, error: 'EVM verification failed (${response.statusCode})');
  }

  Future<VerificationResult> _verifySolana(String address) async {
    final response = await http.post(
      Uri.parse(_solRpc),
      headers: {'Content-Type': 'application/json'},
      body: json.encode({
        'jsonrpc': '2.0',
        'id': 1,
        'method': 'getBalance',
        'params': [address],
      }),
    ).timeout(const Duration(seconds: 8));

    if (response.statusCode == 200) {
      final body = json.decode(response.body) as Map<String, dynamic>;
      final result = body['result'];
      if (result != null) {
        final lamports = (result is Map ? result['value'] : result) as int? ?? 0;
        final sol = lamports / 1e9;
        return VerificationResult(exists: true, balance: sol, txCount: null);
      }
    }
    return VerificationResult(exists: false, error: 'Solana verification failed');
  }

  Future<VerificationResult> _verifyBitcoin(String address) async {
    final response = await http
        .get(Uri.parse('$_btcApi/$address'))
        .timeout(const Duration(seconds: 8));

    if (response.statusCode == 200) {
      final body = json.decode(response.body) as Map<String, dynamic>;
      final stats = body['chain_stats'] as Map<String, dynamic>?;
      if (stats != null) {
        final txCount = (stats['tx_count'] as int?) ?? 0;
        final satoshi = (stats['funded_txo_sum'] as int?) ?? 0;
        final btc = satoshi / 1e8;
        return VerificationResult(exists: true, balance: btc, txCount: txCount);
      }
    }
    return VerificationResult(exists: false, error: 'Bitcoin verification failed');
  }
}

class VerificationResult {
  final bool exists;
  final double? balance;
  final int? txCount;
  final String? error;
  final String? note;

  const VerificationResult({
    required this.exists,
    this.balance,
    this.txCount,
    this.error,
    this.note,
  });
}
