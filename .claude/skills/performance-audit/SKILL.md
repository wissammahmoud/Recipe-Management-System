---
name: performance-audit
description: Analyze time complexity O() and scaling bottlenecks. Use when asked to "audit performance", "check complexity", or "review for scaling".
---

# Performance & Complexity Audit
Analyze code for algorithmic efficiency and scalability, specifically focusing on Big O notation.

## Workflow
1. **Identify Critical Paths**: Focus on loops, recursive calls, and database/network operations.
2. **Calculate Big O**: Determine the Time Complexity $O(n)$ and Space Complexity $O(n)$ for each function.
3. **Scale Analysis**: Evaluate how the function behaves as input grows (e.g., $10^3$ vs $10^6$ records).
4. **Optimization Suggestion**: If complexity is $O(n^2)$ or worse, suggest an alternative approach (e.g., hash maps, memoization).

## Output Template
For each audited function, use this format:
- **Function**: `name()`
- **Time Complexity**: $O(f(n))$
- **Scaling Risk**: [Low | Medium | High]
- **Justification**: Short explanation of why this complexity exists.
- **Recommendation**: (Optional) How to optimize if applicable.

## Examples
- **User**: "Is this function efficient for 1M rows?"
- **Action**: Invoke performance-audit, analyze the nested loop, and identify it as $O(n^2)$ with a "High" scaling risk.
