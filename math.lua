-- Keep site-wide numbering opt-in while allowing native KaTeX \tag commands.
local numbered_environments = {
  equation = true,
  align = true,
  alignat = true,
  gather = true,
  multline = true,
  flalign = true,
}

function Math(formula)
  formula.text = formula.text:gsub('(\\(%a+)%s*{%s*(%a+)%s*})',
    function(original, command, environment)
      if (command == 'begin' or command == 'end') and numbered_environments[environment] then
        return '\\' .. command .. '{' .. environment .. '*}'
      end
      return original
    end)
  return formula
end
