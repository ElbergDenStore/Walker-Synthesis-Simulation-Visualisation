#pragma once

#include <cstddef>
#include <vector>

namespace walkersim {

/// The whole numbers from `begin` up to, but not including, `end`.
struct IndexRange {
  std::size_t begin;
  std::size_t end;

  std::size_t size() const { return end - begin; }
};

/// Cuts `num_items` items into consecutive ranges of `items_per_range`; the last one can be shorter.
std::vector<IndexRange> split_into_ranges(std::size_t num_items, std::size_t items_per_range);

/// The same with ranges of 1, 2, 4, ... items, up to `largest` in one range. For a search that can end early:
/// it handles at most about twice the items it needed, and a long one still has large ranges.
std::vector<IndexRange> split_into_growing_ranges(std::size_t num_items, std::size_t largest);

}  // namespace walkersim
