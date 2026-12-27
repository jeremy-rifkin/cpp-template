#include "factorial.hpp"

#include <libassert/assert.hpp>

int factorial(int number) {
    ASSERT(number >= 0);
    if(number == 0) return 1;
    return number * factorial(number - 1);
}
