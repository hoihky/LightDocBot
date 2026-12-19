#include "calculator.hpp"

#include <stdexcept>

namespace lightdocbot::samples {

double add(double left, double right) {
    return left + right;
}

double divide(double numerator, double denominator) {
    if (denominator == 0.0) {
        throw std::invalid_argument("denominator must not be zero");
    }
    return numerator / denominator;
}

Calculator::Calculator(double initial) : value_(initial) {}

double Calculator::value() const {
    return value_;
}

double Calculator::add(double amount) {
    value_ = ::lightdocbot::samples::add(value_, amount);
    return value_;
}

void Calculator::reset() {
    value_ = 0.0;
}

}  // namespace lightdocbot::samples
