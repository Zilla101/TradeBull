/// Represents a user's connected wallet
class Wallet {
  final String id;
  final String address;
  final String label;
  final String chainName;
  final String chainSymbol;
  final String chainLogoUrl;
  final bool isVerified;
  final bool isPrimary;
  final DateTime addedAt;
  final double? balance; // in USD

  const Wallet({
    required this.id,
    required this.address,
    required this.label,
    required this.chainName,
    required this.chainSymbol,
    required this.chainLogoUrl,
    this.isVerified = false,
    this.isPrimary = false,
    this.balance,
    required this.addedAt,
  });

  Wallet copyWith({
    String? id,
    String? address,
    String? label,
    String? chainName,
    String? chainSymbol,
    String? chainLogoUrl,
    bool? isVerified,
    bool? isPrimary,
    double? balance,
    DateTime? addedAt,
  }) {
    return Wallet(
      id: id ?? this.id,
      address: address ?? this.address,
      label: label ?? this.label,
      chainName: chainName ?? this.chainName,
      chainSymbol: chainSymbol ?? this.chainSymbol,
      chainLogoUrl: chainLogoUrl ?? this.chainLogoUrl,
      isVerified: isVerified ?? this.isVerified,
      isPrimary: isPrimary ?? this.isPrimary,
      balance: balance ?? this.balance,
      addedAt: addedAt ?? this.addedAt,
    );
  }

  String get shortAddress {
    if (address.length <= 12) return address;
    return '${address.substring(0, 6)}...${address.substring(address.length - 4)}';
  }
}
