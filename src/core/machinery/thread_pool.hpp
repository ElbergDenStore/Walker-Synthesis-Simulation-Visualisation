#pragma once

#include <condition_variable>
#include <cstddef>
#include <exception>
#include <functional>
#include <mutex>
#include <thread>
#include <vector>

#include "machinery/ranges.hpp"

namespace walkersim {

/// A loop whose rounds run on several threads:
///
///     ThreadPool pool(4);
///     pool.parallel_for(100, [&](std::size_t item) { ... });
///
/// The thread that calls `parallel_for` works too, so a pool of 4 starts 3 more, and a pool of 1 starts none.
/// The started threads sleep until there is a loop. The queue of waiting items is just a counter: each thread
/// takes the next number, runs that item, and comes back for another. `parallel_for` returns when all items
/// are done. Items run in any order, so two items must never write to the same place. If items throw, all
/// others still run, and then `parallel_for` throws the first exception.
///
/// One mutex guards everything below it. It is free while an item runs; an item should take well over a
/// microsecond, or the threads spend their time on the counter.
class ThreadPool {
 public:
  explicit ThreadPool(int num_threads);
  ~ThreadPool();
  ThreadPool(const ThreadPool&) = delete;
  ThreadPool& operator=(const ThreadPool&) = delete;

  /// Runs `function(0)` to `function(num_items - 1)`. Call it from one thread at a time, not from an item.
  void parallel_for(std::size_t num_items, const std::function<void(std::size_t)>& function);

  /// The same for quick rounds: an item is a range of up to `rounds_per_item` rounds.
  void parallel_for_ranges(std::size_t num_rounds, std::size_t rounds_per_item,
                           const std::function<void(const IndexRange&)>& function);

 private:
  void wait_for_loops();
  void run_items(std::unique_lock<std::mutex>& lock);

  std::vector<std::thread> threads_;

  std::mutex mutex_;
  std::condition_variable loop_started_;
  std::condition_variable loop_finished_;
  const std::function<void(std::size_t)>* function_ = nullptr;
  std::size_t num_items_ = 0;
  std::size_t next_item_ = 0;
  std::size_t num_finished_ = 0;
  std::exception_ptr first_error_;
  bool is_closing_ = false;
};

}  // namespace walkersim
