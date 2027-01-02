#include "machinery/thread_pool.hpp"

#include <stdexcept>
#include <utility>

namespace walkersim {

ThreadPool::ThreadPool(int num_threads) {
  if (num_threads < 1) throw std::invalid_argument("the number of threads must be at least 1");
  for (int thread = 1; thread < num_threads; ++thread) {
    threads_.emplace_back([this] { wait_for_loops(); });
  }
}

ThreadPool::~ThreadPool() {
  {
    const std::lock_guard lock(mutex_);
    is_closing_ = true;
  }
  loop_started_.notify_all();
  for (std::thread& thread : threads_) thread.join();
}

void ThreadPool::parallel_for(std::size_t num_items, const std::function<void(std::size_t)>& function) {
  std::unique_lock lock(mutex_);
  function_ = &function;
  num_items_ = num_items;
  next_item_ = 0;
  num_finished_ = 0;
  loop_started_.notify_all();

  run_items(lock);
  loop_finished_.wait(lock, [this] { return num_finished_ == num_items_; });
  if (first_error_) std::rethrow_exception(std::exchange(first_error_, nullptr));
}

void ThreadPool::parallel_for_ranges(std::size_t num_rounds, std::size_t rounds_per_item,
                                     const std::function<void(const IndexRange&)>& function) {
  const std::vector<IndexRange> ranges = split_into_ranges(num_rounds, rounds_per_item);
  parallel_for(ranges.size(), [&](std::size_t item) { function(ranges[item]); });
}

/// What a started thread does until the pool is destroyed.
void ThreadPool::wait_for_loops() {
  std::unique_lock lock(mutex_);
  while (true) {
    loop_started_.wait(lock, [this] { return is_closing_ || next_item_ < num_items_; });
    if (is_closing_) return;
    run_items(lock);
  }
}

/// Takes and runs items until none is left. The lock is held on entry and on return.
void ThreadPool::run_items(std::unique_lock<std::mutex>& lock) {
  while (next_item_ < num_items_) {
    const std::size_t item = next_item_++;
    lock.unlock();
    std::exception_ptr error;
    try {
      (*function_)(item);
    } catch (...) {
      error = std::current_exception();
    }
    lock.lock();
    if (error && !first_error_) first_error_ = error;
    if (++num_finished_ == num_items_) loop_finished_.notify_one();
  }
}

}  // namespace walkersim
