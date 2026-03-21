import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../models/wallet_model.dart';
import '../services/wallet_verifier_service.dart';
import '../services/wallet_chain_detector.dart';

final walletListProvider =
    StateNotifierProvider<WalletListNotifier, List<Wallet>>((ref) {
  return WalletListNotifier();
});

/// Provides the primary/active wallet address for the AI scanner
final activeWalletProvider = Provider<String?>((ref) {
  final wallets = ref.watch(walletListProvider);
  final primary = wallets.where((w) => w.isPrimary);
  if (primary.isNotEmpty) return primary.first.address;
  if (wallets.isNotEmpty) return wallets.first.address;
  return null;
});

class WalletListNotifier extends StateNotifier<List<Wallet>> {
  WalletListNotifier() : super([]);

  final _verifier = WalletVerifierService();

  /// Add a new wallet and immediately kick off async verification
  Future<AddWalletResult> addWallet({
    required String address,
    String? label,
  }) async {
    // Don't add duplicates
    if (state.any((w) => w.address.toLowerCase() == address.toLowerCase())) {
      return AddWalletResult.duplicate;
    }

    final chain = WalletChainDetector.detect(address);
    if (chain.isUnknown) return AddWalletResult.invalidAddress;

    final logoUrl = _chainLogoUrl(chain.symbol);
    final wallet = Wallet(
      id: 'wallet_${DateTime.now().millisecondsSinceEpoch}',
      address: address,
      label: label ?? '${chain.name} Wallet',
      chainName: chain.name,
      chainSymbol: chain.symbol,
      chainLogoUrl: logoUrl,
      isVerified: false,
      isPrimary: state.isEmpty, // first wallet is primary
      addedAt: DateTime.now(),
    );

    state = [...state, wallet];

    // Kick off background verification
    _verifyInBackground(wallet.id, address, chain.symbol);

    return AddWalletResult.added;
  }

  Future<void> _verifyInBackground(String id, String address, String symbol) async {
    final result = await _verifier.verify(address, symbol);
    if (result.exists) {
      state = state.map((w) {
        if (w.id == id) return w.copyWith(isVerified: true, balance: result.balance);
        return w;
      }).toList();
    } else {
      // Don't remove it — just mark it verified with 0 balance if it's an empty new wallet,
      // or keep it unverified if it was a network error.
      state = state.map((w) {
        if (w.id == id) {
          if (result.error != null) {
            // Keep unverified, user can retry
            return w.copyWith(isVerified: false, balance: 0.0);
          } else {
            // Address is valid but empty
            return w.copyWith(isVerified: true, balance: 0.0);
          }
        }
        return w;
      }).toList();
    }
  }

  void removeWallet(String id) {
    state = state.where((w) => w.id != id).toList();
    // If removed was primary, make first remaining wallet primary
    if (state.isNotEmpty && !state.any((w) => w.isPrimary)) {
      state = [state.first.copyWith(isPrimary: true), ...state.skip(1)];
    }
  }

  void setPrimary(String id) {
    state = state.map((w) => w.copyWith(isPrimary: w.id == id)).toList();
  }

  void relabelWallet(String id, String newLabel) {
    state = state.map((w) => w.id == id ? w.copyWith(label: newLabel) : w).toList();
  }

  String _chainLogoUrl(String symbol) {
    const cmcIds = {
      'BTC': '1', 'ETH': '1027', 'SOL': '5426', 'MATIC': '3890',
      'BNB': '1839', 'AVAX': '5805', 'DOT': '6636', 'ADA': '2010',
      'ATOM': '3794',
    };
    final id = cmcIds[symbol.toUpperCase()];
    if (id != null) {
      return 'https://s2.coinmarketcap.com/static/img/coins/64x64/$id.png';
    }
    return '';
  }
}

enum AddWalletResult { added, duplicate, invalidAddress }
