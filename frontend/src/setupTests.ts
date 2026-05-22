import '@testing-library/jest-dom/vitest'

Element.prototype.getBoundingClientRect = function () {
  return {
    width: 1024,
    height: 320,
    top: 0,
    left: 0,
    bottom: 320,
    right: 1024,
    x: 0,
    y: 0,
    toJSON: () => {},
  }
}
