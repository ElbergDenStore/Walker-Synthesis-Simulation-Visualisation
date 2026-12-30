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

}  // namespace walkersim
