-- Assign compact anchors before Pandoc generates the table of contents.
function Pandoc(document)
  local anchors = {}
  local number = 0
  document = document:walk({Header = function(header)
    number = number + 1
    local identifier = 'section-' .. number
    anchors[header.identifier] = identifier
    header.identifier = identifier
    return header
  end})
  return document:walk({Link = function(link)
    if link.target:sub(1, 1) == '#' then
      local identifier = anchors[link.target:sub(2)]
      if identifier then
        link.target = '#' .. identifier
        return link
      end
    end
  end})
end
