import 'dart:ui';
import 'dart:math' as math;
import 'package:flutter/material.dart';
import '../theme/app_theme.dart';

/// Renders a deep, slowly moving mesh gradient background with glowing orbs.
/// Gives the app that ultra-premium "Phantom / Vercel" dark mode aesthetic.
class AnimatedMeshBackground extends StatefulWidget {
  final Widget child;
  const AnimatedMeshBackground({super.key, required this.child});

  @override
  State<AnimatedMeshBackground> createState() => _AnimatedMeshBackgroundState();
}

class _AnimatedMeshBackgroundState extends State<AnimatedMeshBackground>
    with SingleTickerProviderStateMixin {
  late AnimationController _controller;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 20),
    )..repeat();
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    
    // Only show mesh in dark mode. Light mode gets a clean slightly frosty background.
    if (!isDark) {
      return Container(
        color: AppTheme.lightBackground,
        child: widget.child,
      );
    }

    return Stack(
      children: [
        // Pure black base
        Container(color: AppTheme.darkBackground),
        
        // Animated glowing orbs
        AnimatedBuilder(
          animation: _controller,
          builder: (context, _) {
            final t = _controller.value * 2 * math.pi;
            return Stack(
              children: [
                // Top Right Purple Orb
                Positioned(
                  top: -100 + math.sin(t) * 50,
                  right: -50 + math.cos(t) * 50,
                  child: Container(
                    width: 300,
                    height: 300,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      color: AppTheme.primary.withOpacity(0.15),
                    ),
                  ),
                ),
                // Center Left Teal/Green Orb
                Positioned(
                  top: MediaQuery.of(context).size.height * 0.4 + math.cos(t) * 40,
                  left: -150 + math.sin(t) * 40,
                  child: Container(
                    width: 400,
                    height: 400,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      color: const Color(0xFF39FF14).withOpacity(0.08), // Neon Green
                    ),
                  ),
                ),
                // Bottom Center Pinkish Orb
                Positioned(
                  bottom: -150 + math.sin(t * 1.5) * 60,
                  right: MediaQuery.of(context).size.width * 0.2 + math.cos(t * 0.8) * 60,
                  child: Container(
                    width: 350,
                    height: 350,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      color: AppTheme.error.withOpacity(0.1),
                    ),
                  ),
                ),
              ],
            );
          },
        ),

        // Massive blur layer to blend the orbs into a mesh gradient
        BackdropFilter(
          filter: ImageFilter.blur(sigmaX: 80, sigmaY: 80),
          child: Container(color: Colors.transparent),
        ),

        // The actual content on top
        widget.child,
      ],
    );
  }
}
