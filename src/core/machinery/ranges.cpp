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

}  // namespace walkersim
