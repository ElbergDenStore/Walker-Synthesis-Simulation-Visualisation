#include "machinery/ranges.hpp"

#include <algorithm>
#include <stdexcept>

namespace walkersim {

std::vector<IndexRange> split_into_ranges(std::size_t num_items, std::size_t items_per_range) {
  if (items_per_range == 0) throw std::invalid_argument("a range must hold at least one item");
  std::vector<IndexRange> ranges;
  for (std::size_t begin = 0; begin < num_items; begin += items_per_range) {
    ranges.push_back({begin, std::min(begin + items_per_range, num_items)});
  }
  return ranges;
}

std::vector<IndexRange> split_into_growing_ranges(std::size_t num_items, std::size_t largest) {
  if (largest == 0) throw std::invalid_argument("a range must hold at least one item");
  std::vector<IndexRange> ranges;
  std::size_t size = 1;
  for (std::size_t begin = 0; begin < num_items; begin = ranges.back().end) {
    ranges.push_back({begin, std::min(begin + size, num_items)});
    size = std::min(2 * size, largest);
  }
  return ranges;
}

}  // namespace walkersim
